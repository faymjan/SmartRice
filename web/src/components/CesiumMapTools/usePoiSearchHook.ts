import {
  BillboardGraphics,
  Cartesian2,
  Cartesian3,
  Color,
  ConstantProperty,
  CustomDataSource,
  Entity,
  HeightReference,
  HorizontalOrigin,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  LabelGraphics,
  VerticalOrigin,
  Viewer
} from "cesium";
import { onBeforeUnmount, ref } from "vue";
import { appLogger } from "@/utils/logger";
import { poiSearch } from "@/api/geo/geo-service";
import type { PoiSearchInfo } from "@/api/geo/geo-service/types";
import PoiImg from "@/assets/images/poi.png";
import PoiActiveImg from "@/assets/images/poi-active.png";

interface UsePoiSearchHookOptions {
  getViewer?: () => Viewer | undefined;
}

export const usePoiSearchHook = (options: UsePoiSearchHookOptions) => {
  let placeSearchTimer: ReturnType<typeof setTimeout> | null = null;
  const placeKeyword = ref("");
  const placeSearching = ref(false);
  const placeResults = ref<PoiSearchInfo[]>([]);
  const placeTotal = ref(0);
  const placeSearched = ref(false);
  const placeResultsOnMap = ref(false);
  let placeResultDataSource: CustomDataSource | null = null;
  const selectedPoiDetail = ref<PoiSearchInfo | null>(null);
  let selectedPoiEntity: Entity | null = null;
  let poiPickHandler: ScreenSpaceEventHandler | null = null;

  const resetActivePoiMarker = () => {
    if (!selectedPoiEntity?.billboard) {
      selectedPoiEntity = null;
      return;
    }
    selectedPoiEntity.billboard.image = new ConstantProperty(PoiImg);
    selectedPoiEntity = null;
  };

  const closePoiDetailPopup = () => {
    selectedPoiDetail.value = null;
    resetActivePoiMarker();
  };

  const parseLonlat = (_item: PoiSearchInfo) => {
    const lonlat = _item?.lonlat ? String(_item.lonlat) : "";
    const parts = lonlat.split(",").map((v) => Number(v.trim()));
    if (parts.length < 2 || Number.isNaN(parts[0]) || Number.isNaN(parts[1])) {
      return null;
    }
    return { lon: parts[0], lat: parts[1] };
  };

  const clearPoiEntities = () => {
    const viewer = options.getViewer?.();
    const ds = placeResultDataSource;
    resetActivePoiMarker();
    selectedPoiDetail.value = null;
    if (poiPickHandler) {
      poiPickHandler.destroy();
      poiPickHandler = null;
    }
    if (viewer && ds) {
      viewer.dataSources.remove(ds, true);
      placeResultDataSource = null;
    }
  };

  const loadPoiEntities = (_rows: PoiSearchInfo[], flyToOnLoad = false) => {
    const viewer = options.getViewer?.();
    if (!viewer) return;

    clearPoiEntities();
    const ds = new CustomDataSource("poi-search-results");

    _rows.forEach((item, idx) => {
      const point = parseLonlat(item);
      if (!point) return;
      ds.entities.add({
        id: item.hotPointID || `poi-${idx}`,
        name: item.name || `POI-${idx + 1}`,
        position: Cartesian3.fromDegrees(point.lon, point.lat, 0),
        properties: {
          poiData: item
        },
        billboard: new BillboardGraphics({
          image: new ConstantProperty(PoiImg),
          scale: 0.5,
          verticalOrigin: VerticalOrigin.BOTTOM,
          horizontalOrigin: HorizontalOrigin.CENTER,
          heightReference: HeightReference.CLAMP_TO_GROUND
        }),
        label: new LabelGraphics({
          text: item.address || item.name || "",
          show: !!item.name,
          fillColor: Color.WHITE,
          font: "13px sans-serif",
          showBackground: true,
          backgroundColor: Color.fromCssColorString("rgba(0, 26, 44, 0.72)"),
          pixelOffset: new Cartesian2(0, 12),
          verticalOrigin: VerticalOrigin.TOP
        })
      });
    });

    viewer.dataSources.add(ds);
    placeResultDataSource = ds;
    if (poiPickHandler) {
      poiPickHandler.destroy();
      poiPickHandler = null;
    }
    poiPickHandler = new ScreenSpaceEventHandler(viewer.scene.canvas);
    poiPickHandler.setInputAction((movement: { position: Cartesian2 }) => {
      const picked = viewer.scene.pick(movement.position);
      const pickedEntity = (picked as { id?: Entity })?.id;
      appLogger.debug('##pickedEntity', pickedEntity, `ds.entities.contains(pickedEntity)::`);
      if (!pickedEntity /* || !ds.entities.contains(pickedEntity)*/) {
        return;
      }
      if (selectedPoiEntity?.id !== pickedEntity.id) {
        resetActivePoiMarker();
      }
      if (pickedEntity.billboard) {
        pickedEntity.billboard.image = new ConstantProperty(PoiActiveImg);
      }
      selectedPoiEntity = pickedEntity;
      const poiData = pickedEntity.properties?.poiData?.getValue?.(viewer.clock.currentTime) as PoiSearchInfo | undefined;
      selectedPoiDetail.value = poiData ?? null;
      appLogger.debug('##selectedPoiDetail', selectedPoiDetail.value);
    }, ScreenSpaceEventType.LEFT_CLICK);

    if (flyToOnLoad && ds.entities.values.length > 0) {
      void viewer.flyTo(ds, { duration: 0.9 });
    }
  };

  const handlePlaceSearch = () => {
    const keyword = placeKeyword.value.trim();
    if (!keyword) {
      placeResults.value = [];
      placeTotal.value = 0;
      placeSearched.value = false;
      return;
    }
    placeSearching.value = true;
    if (placeSearchTimer) clearTimeout(placeSearchTimer);
    placeSearchTimer = setTimeout(async () => {
      placeSearched.value = true;
      try {
        const resp = await poiSearch({ keyWord: keyword });
        const rows = resp?.data?.rows ?? [];
        placeTotal.value = Number(resp?.data?.total || 0);
        placeResults.value = Array.isArray(rows) ? rows : [];
        if (placeResults.value.length > 0) {
          placeResultsOnMap.value = true;
          loadPoiEntities(placeResults.value, true);
        } else {
          placeResultsOnMap.value = false;
          clearPoiEntities();
        }
      } catch (_e) {
        placeResults.value = [];
        placeTotal.value = 0;
        placeResultsOnMap.value = false;
        clearPoiEntities();
      } finally {
        placeSearching.value = false;
        placeSearchTimer = null;
      }
    }, 260);
  };

  const handlePlaceReset = () => {
    placeKeyword.value = "";
    placeResults.value = [];
    placeTotal.value = 0;
    placeSearched.value = false;
    placeResultsOnMap.value = false;
    clearPoiEntities();
    placeSearching.value = false;
    if (placeSearchTimer) {
      clearTimeout(placeSearchTimer);
      placeSearchTimer = null;
    }
  };

  const handlePlaceResultMapToggle = (_checked: boolean | string | number) => {
    if (_checked) {
      loadPoiEntities(placeResults.value);
      return;
    }
    clearPoiEntities();
  };

  const handleLocatePlace = (_item: PoiSearchInfo) => {
    const point = parseLonlat(_item);
    if (!point) {
      return;
    }
    const viewer = options.getViewer?.();
    if (!viewer) return;
    viewer.camera.flyTo({
      destination: Cartesian3.fromDegrees(point.lon, point.lat, 1500),
      duration: 0.9
    });
  };

  const formatRegion = (_item: PoiSearchInfo) => {
    return [_item.province, _item.county].filter(Boolean).join(" ");
  };

  onBeforeUnmount(() => {
    if (placeSearchTimer) {
      clearTimeout(placeSearchTimer);
      placeSearchTimer = null;
    }
    clearPoiEntities();
  });

  return {
    placeKeyword,
    placeSearching,
    placeResults,
    placeTotal,
    placeSearched,
    placeResultsOnMap,
    selectedPoiDetail,
    handlePlaceSearch,
    handlePlaceReset,
    handlePlaceResultMapToggle,
    handleLocatePlace,
    closePoiDetailPopup,
    formatRegion
  };
};
