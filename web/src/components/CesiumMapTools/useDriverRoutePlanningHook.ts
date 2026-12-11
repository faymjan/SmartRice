import {
  Cartesian2,
  Cartesian3,
  Color,
  CustomDataSource,
  HeightReference,
  PolylineGlowMaterialProperty,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  VerticalOrigin,
  Viewer
} from "cesium";
import { onBeforeUnmount, ref } from "vue";
import { driverRoutePlanning, reverseGeocoding } from "@/api/geo/geo-service";

interface UseDriverRoutePlanningHookOptions {
  getViewer?: () => Viewer | undefined;
}

type PickTarget = "start" | "end" | null;

export const useDriverRoutePlanningHook = (options: UseDriverRoutePlanningHookOptions) => {
  const startCoord = ref("");
  const endCoord = ref("");
  const startAddress = ref("");
  const endAddress = ref("");

  const routePlanningRawResult = ref<Record<string, any> | null>(null);
  const routeSummary = ref<{ distance: string; duration: string } | null>(null);
  const routeSteps = ref<Array<{
    instruction: string;
    distance?: string;
    remainDistance?: string;
    trafficHint?: string;
    iconClass: string;
    lon?: number;
    lat?: number;
  }>>([]);

  const selectedStepIndex = ref<number | null>(null);
  const pickingTarget = ref<PickTarget>(null);

  let pickHandler: ScreenSpaceEventHandler | null = null;
  let markerDataSource: CustomDataSource | null = null;
  let routeDataSource: CustomDataSource | null = null;

  const parseCoord = (value: string) => {
    const parts = value.split(",").map((item) => Number(item.trim()));
    if (parts.length < 2 || Number.isNaN(parts[0]) || Number.isNaN(parts[1])) return null;
    return { lon: parts[0], lat: parts[1] };
  };

  const isInChinaRange = (lon: number, lat: number) => {
    return lon >= 73.0 && lon <= 135.5 && lat >= 3.5 && lat <= 53.5;
  };

  const stopPick = () => {
    pickingTarget.value = null;
    if (pickHandler) {
      pickHandler.destroy();
      pickHandler = null;
    }
  };

  const ensureMarkerDataSource = (viewer: Viewer) => {
    if (markerDataSource) return markerDataSource;
    markerDataSource = new CustomDataSource("drive-plan-points");
    viewer.dataSources.add(markerDataSource);
    return markerDataSource;
  };

  const ensureRouteDataSource = (viewer: Viewer) => {
    if (routeDataSource) return routeDataSource;
    routeDataSource = new CustomDataSource("drive-plan-route");
    viewer.dataSources.add(routeDataSource);
    return routeDataSource;
  };

  const clearRouteResult = () => {
    routePlanningRawResult.value = null;
    routeSummary.value = null;
    routeSteps.value = [];
    selectedStepIndex.value = null;
    if (routeDataSource) {
      routeDataSource.entities.removeAll();
    }
  };

  const drawMarker = (target: Exclude<PickTarget, null>, value: string) => {
    const viewer = options.getViewer?.();
    if (!viewer) return;
    const point = parseCoord(value);
    if (!point) return;
    const ds = ensureMarkerDataSource(viewer);
    ds.entities.removeById(target);
    ds.entities.add({
      id: target,
      position: Cartesian3.fromDegrees(point.lon, point.lat, 0),
      point: {
        pixelSize: 10,
        color: target === "start" ? Color.LIME : Color.ORANGE,
        outlineColor: Color.WHITE,
        outlineWidth: 2,
        heightReference: HeightReference.CLAMP_TO_GROUND
      },
      label: {
        text: target === "start" ? "起点" : "终点",
        fillColor: Color.WHITE,
        font: "12px sans-serif",
        showBackground: true,
        backgroundColor: Color.fromCssColorString("rgba(0, 26, 44, 0.72)"),
        verticalOrigin: VerticalOrigin.BOTTOM,
        pixelOffset: new Cartesian2(0, -16)
      }
    });
  };

  const toLonLatString = (position: Cartesian3, viewer: Viewer) => {
    const cartographic = viewer.scene.globe.ellipsoid.cartesianToCartographic(position);
    if (!cartographic) return null;
    const lon = Number((cartographic.longitude * 180 / Math.PI).toFixed(6));
    const lat = Number((cartographic.latitude * 180 / Math.PI).toFixed(6));
    return `${lon},${lat}`;
  };

  const parseAddressByCoord = async (target: Exclude<PickTarget, null>, lon: number, lat: number) => {
    if (!isInChinaRange(lon, lat)) {
      if (target === "start") startAddress.value = "";
      else endAddress.value = "";
      return;
    }

    if (target === "start") startAddress.value = "地址解析中...";
    else endAddress.value = "地址解析中...";

    try {
      const resp = await reverseGeocoding({ longitude: lon, latitude: lat });
      const address = resp?.data?.formattedAddress || "";
      if (target === "start") startAddress.value = address;
      else endAddress.value = address;
    } catch {
      if (target === "start") startAddress.value = "";
      else endAddress.value = "";
    }
  };

  const startPick = (target: Exclude<PickTarget, null>) => {
    const viewer = options.getViewer?.();
    if (!viewer) return;
    stopPick();
    pickingTarget.value = target;
    pickHandler = new ScreenSpaceEventHandler(viewer.scene.canvas);
    pickHandler.setInputAction((movement: { position: Cartesian2 }) => {
      if (!pickingTarget.value) return;
      const ray = viewer.camera.getPickRay(movement.position);
      const cartesian = ray ? viewer.scene.globe.pick(ray, viewer.scene) : null;
      if (!cartesian) return;
      const value = toLonLatString(cartesian, viewer);
      if (!value) return;
      const point = parseCoord(value);
      if (!point) return;

      if (pickingTarget.value === "start") {
        startCoord.value = value;
        drawMarker("start", value);
        void parseAddressByCoord("start", point.lon, point.lat);
      } else {
        endCoord.value = value;
        drawMarker("end", value);
        void parseAddressByCoord("end", point.lon, point.lat);
      }
      stopPick();
    }, ScreenSpaceEventType.LEFT_CLICK);
  };

  const swapCoord = () => {
    const tmp = startCoord.value;
    startCoord.value = endCoord.value;
    endCoord.value = tmp;
    const tmpAddress = startAddress.value;
    startAddress.value = endAddress.value;
    endAddress.value = tmpAddress;
    if (startCoord.value) drawMarker("start", startCoord.value);
    if (endCoord.value) drawMarker("end", endCoord.value);
    clearRouteResult();
  };

  const resetCoord = () => {
    startCoord.value = "";
    endCoord.value = "";
    startAddress.value = "";
    endAddress.value = "";
    stopPick();
    if (markerDataSource) {
      markerDataSource.entities.removeAll();
    }
    clearRouteResult();
  };

  const toArray = <T = any>(value: any): T[] => {
    if (value == null) return [];
    return Array.isArray(value) ? value : [value];
  };

  const parseDistanceToMeters = (valueRaw: string | number, numericAsKm = false) => {
    const value = String(valueRaw || "").trim();
    if (!value) return 0;
    const num = Number(value.replace(/[^\d.]/g, ""));
    if (Number.isNaN(num)) return 0;
    if (value.includes("公里") || value.toLowerCase().includes("km")) {
      return Math.round(num * 1000);
    }
    if (numericAsKm && !/[a-zA-Z\u4e00-\u9fa5]/.test(value)) {
      return Math.round(num * 1000);
    }
    return Math.round(num);
  };

  const formatMeters = (meters: number) => {
    if (!Number.isFinite(meters) || meters <= 0) return "";
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)}公里`;
    }
    return `${Math.round(meters)}米`;
  };

  const formatDistance = (distanceRaw: string | number) => {
    if (distanceRaw == null || distanceRaw === "") return "--";
    if (typeof distanceRaw === "number") {
      return `${distanceRaw}公里`;
    }
    const text = String(distanceRaw).trim();
    if (!text) return "--";
    if (/公里|米|km/i.test(text)) return text;
    const n = Number(text);
    if (!Number.isNaN(n)) {
      return n < 50 ? `${n}公里` : `${n}米`;
    }
    return text;
  };

  const formatDuration = (durationRaw: string | number) => {
    if (durationRaw == null || durationRaw === "") return "--";
    const n = Number(durationRaw);
    if (Number.isNaN(n)) return String(durationRaw);
    if (n < 60) return `${n}秒`;
    const minute = Math.round(n / 60);
    if (minute < 60) return `${minute}分钟`;
    const h = Math.floor(minute / 60);
    const m = minute % 60;
    return m > 0 ? `${h}小时${m}分钟` : `${h}小时`;
  };

  const parseLonLatPair = (text: string) => {
    const parts = text.split(",").map((item) => Number(item.trim()));
    if (parts.length < 2 || Number.isNaN(parts[0]) || Number.isNaN(parts[1])) {
      return null;
    }
    return [parts[0], parts[1]] as [number, number];
  };

  const parseRouteCoordsFromText = (text: string) => {
    const chunks = text.split(/[;|]/g).map((item) => item.trim()).filter(Boolean);
    const points: Array<[number, number]> = [];
    chunks.forEach((item) => {
      const point = parseLonLatPair(item);
      if (point) {
        points.push(point);
      }
    });
    return points;
  };

  const parseStepCoord = (item: Record<string, any>) => {
    const coordCandidates = [
      item?.lonlat,
      item?.point,
      item?.segmentPoint,
      item?.position,
      item?.startPoint
    ].filter(Boolean);
    for (const candidate of coordCandidates) {
      const text = String(candidate).trim();
      const parsed = parseLonLatPair(text);
      if (parsed) {
        return { lon: parsed[0], lat: parsed[1] };
      }
      const points = parseRouteCoordsFromText(text);
      if (points.length > 0) {
        return { lon: points[0][0], lat: points[0][1] };
      }
    }
    return null;
  };

  const getStepIconClass = (instruction: string) => {
    const text = instruction || "";
    if (/左转/.test(text)) return "fas fa-arrow-turn-up";
    if (/右转/.test(text)) return "fas fa-arrow-turn-down";
    if (/掉头|调头/.test(text)) return "fas fa-rotate-left";
    if (/直行/.test(text)) return "fas fa-arrow-up";
    if (/靠左/.test(text)) return "fas fa-arrow-left";
    if (/靠右/.test(text)) return "fas fa-arrow-right";
    if (/进入环岛|环岛/.test(text)) return "fas fa-arrows-spin";
    if (/到达终点|目的地/.test(text)) return "fas fa-flag-checkered";
    return "fas fa-location-arrow";
  };

  const drawRouteOnMap = (points: Array<[number, number]>) => {
    const viewer = options.getViewer?.();
    if (!viewer || points.length < 2) return;
    const ds = ensureRouteDataSource(viewer);
    ds.entities.removeAll();
    const degrees = points.flatMap((item) => item);
    ds.entities.add({
      id: "drive-route-line",
      polyline: {
        positions: Cartesian3.fromDegreesArray(degrees),
        width: 5,
        material: new PolylineGlowMaterialProperty({
          color: Color.fromCssColorString("#40c4ff"),
          glowPower: 0.15
        }),
        depthFailMaterial: new PolylineGlowMaterialProperty({
          color: Color.fromCssColorString("#40c4ff"),
          glowPower: 0.15
        }),
        clampToGround: true
      }
    });
    void viewer.flyTo(ds, { duration: 0.8 });
  };

  const extractRouteSummary = (routeResult: Record<string, any>) => {
    const simple = routeResult?.simple || {};
    const distance = routeResult?.distance || simple?.distance || simple?.totalDistance || "";
    const duration = routeResult?.duration || routeResult?.time || simple?.time || simple?.duration || "";
    if (!distance && !duration) return null;
    return {
      distance: formatDistance(distance),
      duration: formatDuration(duration)
    };
  };

  const extractRouteSteps = (routeResult: Record<string, any>, routePoints: Array<[number, number]>) => {
    const routeItems = toArray<Record<string, any>>(routeResult?.routes?.item || routeResult?.routes);
    const simpleItems = toArray<Record<string, any>>(routeResult?.simple?.item || routeResult?.simple);
    const distanceByRouteId = new Map<number, number>();
    simpleItems.forEach((item) => {
      const segmentNumber = item?.segmentNumber;
      const streetDistance = Number(item?.streetDistance);
      if (!Number.isFinite(streetDistance) || streetDistance <= 0) return;
      if (typeof segmentNumber === "number") {
        distanceByRouteId.set(segmentNumber, streetDistance);
        return;
      }
      if (typeof segmentNumber === "string" && /^\d+$/.test(segmentNumber.trim())) {
        distanceByRouteId.set(Number(segmentNumber.trim()), streetDistance);
      }
    });

    const totalMeters = parseDistanceToMeters(routeResult?.distance || routeResult?.simple?.distance || "", true);
    let consumedMeters = 0;
    const midSteps = routeItems
      .map((item, idx) => {
        const instruction = item?.strguide || item?.instruction || item?.guide || item?.streetName || "";
        const stepId = Number(item?.id);
        const exactDistanceMeters = Number.isFinite(stepId) ? (distanceByRouteId.get(stepId) || 0) : 0;
        const distance = item?.segmentDistance || item?.distance || (exactDistanceMeters > 0 ? `${exactDistanceMeters}米` : "");
        if (!instruction) return null;
        const stepMeters = exactDistanceMeters > 0 ? exactDistanceMeters : parseDistanceToMeters(String(distance || ""));
        consumedMeters += stepMeters;
        const remainMeters = totalMeters > 0 ? Math.max(0, totalMeters - consumedMeters) : 0;
        const trafficMatch = String(instruction).match(/(\d+)\s*个?红绿灯/);
        const trafficHint = item?.signage
          ? String(item.signage)
          : (trafficMatch ? `${trafficMatch[1]}个红绿灯` : (/红绿灯|信号灯/.test(String(instruction)) ? "含红绿灯" : ""));
        const coord = parseStepCoord({ ...item, point: item?.turnlatlon }) || (routePoints[idx] ? { lon: routePoints[idx][0], lat: routePoints[idx][1] } : null);
        return {
          instruction: String(instruction),
          distance: distance ? String(distance) : "",
          remainDistance: stepMeters > 0 && totalMeters > 0 ? formatMeters(remainMeters) : "",
          trafficHint,
          iconClass: getStepIconClass(String(instruction)),
          lon: coord?.lon,
          lat: coord?.lat
        };
      })
      .filter(Boolean) as Array<{
        instruction: string;
        distance?: string;
        remainDistance?: string;
        trafficHint?: string;
        iconClass: string;
        lon?: number;
        lat?: number;
      }>;

    const startPoint = parseCoord(startCoord.value);
    const endPoint = parseCoord(endCoord.value);
    const stepsWithBoundary: Array<{
      instruction: string;
      distance?: string;
      remainDistance?: string;
      trafficHint?: string;
      iconClass: string;
      lon?: number;
      lat?: number;
    }> = [];

    if (startPoint) {
      stepsWithBoundary.push({
        instruction: startAddress.value || "起点",
        distance: "",
        remainDistance: totalMeters > 0 ? formatMeters(totalMeters) : "",
        trafficHint: "起点",
        iconClass: "fas fa-play",
        lon: startPoint.lon,
        lat: startPoint.lat
      });
    }

    stepsWithBoundary.push(...midSteps);

    if (endPoint) {
      stepsWithBoundary.push({
        instruction: endAddress.value || "终点",
        distance: "",
        remainDistance: totalMeters > 0 ? "0米" : "",
        trafficHint: "终点",
        iconClass: "fas fa-flag-checkered",
        lon: endPoint.lon,
        lat: endPoint.lat
      });
    }

    return stepsWithBoundary;
  };

  const extractRoutePoints = (routeResult: Record<string, any>) => {
    const textCandidates = [
      routeResult?.routelatlon,
      routeResult?.routeLatLon,
      routeResult?.polyline,
      routeResult?.shape,
      routeResult?.line,
      routeResult?.simple?.routelatlon
    ].filter(Boolean).map((item) => String(item));
    for (const text of textCandidates) {
      const points = parseRouteCoordsFromText(text);
      if (points.length > 1) {
        return points;
      }
    }
    return [] as Array<[number, number]>;
  };

  const toggleStepHighlight = (step: { lon?: number; lat?: number }, index: number) => {
    const viewer = options.getViewer?.();
    if (!viewer || step.lon == null || step.lat == null) return;
    const ds = ensureRouteDataSource(viewer);
    if (selectedStepIndex.value === index) {
      ds.entities.removeById("drive-route-step-highlight");
      selectedStepIndex.value = null;
      return;
    }
    selectedStepIndex.value = index;
    ds.entities.removeById("drive-route-step-highlight");
    ds.entities.add({
      id: "drive-route-step-highlight",
      position: Cartesian3.fromDegrees(step.lon, step.lat, 0),
      point: {
        pixelSize: 14,
        color: Color.fromCssColorString("#ffd54f"),
        outlineColor: Color.fromCssColorString("#ff6f00"),
        outlineWidth: 3,
        heightReference: HeightReference.CLAMP_TO_GROUND
      }
    });
    viewer.camera.flyTo({
      destination: Cartesian3.fromDegrees(step.lon, step.lat, 1200),
      duration: 0.8
    });
  };

  const handleSearch = async () => {
    if (!startCoord.value || !endCoord.value) {
      return;
    }
    clearRouteResult();
    try {
      const resp = await driverRoutePlanning({
        orig: startCoord.value,
        dest: endCoord.value,
        style: "0"
      });
      const routeResult = resp?.data?.result;
      routePlanningRawResult.value = routeResult || null;
      if (!routeResult) {
        return;
      }
      routeSummary.value = extractRouteSummary(routeResult);
      const points = extractRoutePoints(routeResult);
      routeSteps.value = extractRouteSteps(routeResult, points);
      if (points.length > 1) {
        drawRouteOnMap(points);
      }
    } catch {
      clearRouteResult();
    }
  };

  onBeforeUnmount(() => {
    stopPick();
    const viewer = options.getViewer?.();
    if (viewer && markerDataSource) {
      viewer.dataSources.remove(markerDataSource, true);
    }
    if (viewer && routeDataSource) {
      viewer.dataSources.remove(routeDataSource, true);
    }
    markerDataSource = null;
    routeDataSource = null;
  });

  return {
    // state
    startCoord,
    endCoord,
    startAddress,
    endAddress,
    pickingTarget,
    routePlanningRawResult,
    routeSummary,
    routeSteps,
    selectedStepIndex,
    // actions
    startPick,
    swapCoord,
    resetCoord,
    handleSearch,
    toggleStepHighlight
  };
};

