import {
  BoundingSphere,
  Cartesian2,
  Cartesian3,
  Color,
  CustomDataSource,
  HeightReference,
  PolylineGlowMaterialProperty,
  VerticalOrigin,
  Viewer
} from "cesium";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { districtSearch, districtTree } from "@/api/geo/geo-service";
import type { DistrictInfo, DistrictTreeNode } from "@/api/geo/geo-service/types";

type DistrictNodeLevel = "province" | "city" | "district";

interface UseDistrictLocateHookOptions {
  getViewer?: () => Viewer | undefined;
  autoLocateOnSelect?: boolean;
}

export const useDistrictLocateHook = (options: UseDistrictLocateHookOptions) => {
  const loading = ref(false);
  const keyword = ref("");
  const activeCode = ref<string>("");
  const rawTree = ref<DistrictTreeNode[]>([]);
  const districtBoundaryDataSource = ref<CustomDataSource | null>(null);
  const districtRequestSeq = ref(0);

  const buildProvinceGroups = (tree: DistrictTreeNode[]) => {
    return tree
      .map((province) => {
        const cities = (province.children || []).map((city) => {
          const districts = (city.children || [])
            .map((d) => ({ code: d.code, name: d.name }))
            .filter((d) => d.code && d.name);
          return {
            code: city.code,
            name: city.name,
            districts
          };
        });
        return {
          code: province.code,
          name: province.name,
          cities: cities.filter((c) => c.code && c.name)
        };
      })
      .filter((p) => p.code && p.name);
  };

  const filterTree = (nodes: DistrictTreeNode[], kw: string): DistrictTreeNode[] => {
    const normalized = kw.trim().toLowerCase();
    if (!normalized) return nodes;
    const walk = (node: DistrictTreeNode): DistrictTreeNode | null => {
      const name = String(node.name || "");
      const hit = name.toLowerCase().includes(normalized);
      if (hit) return node;
      const children = Array.isArray(node.children) ? node.children : [];
      const keptChildren = children.map(walk).filter(Boolean) as DistrictTreeNode[];
      if (keptChildren.length > 0) {
        return { ...node, children: keptChildren };
      }
      return null;
    };
    return nodes.map(walk).filter(Boolean) as DistrictTreeNode[];
  };

  const filteredProvinceGroups = computed(() => {
    const tree = filterTree(rawTree.value, keyword.value);
    return buildProvinceGroups(tree);
  });

  const handleSearch = () => {
    // 过滤逻辑由 computed 自动处理
  };

  const handleReset = () => {
    keyword.value = "";
    activeCode.value = "";
    districtRequestSeq.value += 1;
    clearDistrictBoundary();
  };

  const parseBoundaryText = (boundaryText: string) => {
    const pointPattern = /(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)/g;
    const rings: number[][] = [];
    const groups = boundaryText.split("|").map((item) => item.trim()).filter(Boolean);
    groups.forEach((group) => {
      const coords: number[] = [];
      pointPattern.lastIndex = 0;
      let match = pointPattern.exec(group);
      while (match) {
        coords.push(Number(match[1]), Number(match[2]));
        match = pointPattern.exec(group);
      }
      if (coords.length >= 4) {
        rings.push(coords);
      }
    });
    return rings;
  };

  const collectBoundaryTexts = (node?: DistrictInfo): string[] => {
    if (!node) return [];
    const current = typeof node.boundary === "string" && node.boundary.trim() ? [node.boundary.trim()] : [];
    const children = Array.isArray(node.children) ? node.children : [];
    return children.reduce<string[]>((acc, child) => acc.concat(collectBoundaryTexts(child)), current);
  };

  const ensureDistrictBoundaryDataSource = async (_viewer: Viewer) => {
    if (districtBoundaryDataSource.value) return districtBoundaryDataSource.value;
    const dataSource = new CustomDataSource("district-boundary");
    await _viewer.dataSources.add(dataSource);
    districtBoundaryDataSource.value = dataSource;
    return dataSource;
  };

  const clearDistrictBoundary = () => {
    districtBoundaryDataSource.value?.entities.removeAll();
  };

  const locateDistrictBoundary = async (payload: { code: string; name: string; level: DistrictNodeLevel }) => {
    if (!options.autoLocateOnSelect) return;
    const _viewer = options.getViewer?.();
    if (!_viewer) return;
    const reqId = ++districtRequestSeq.value;
    try {
      const resp = await districtSearch({
        keyword: payload.code || payload.name,
        childLevel: 0,
        extensions: true
      });
      if (reqId !== districtRequestSeq.value) return;
      const boundaries = collectBoundaryTexts(resp?.data);
      const rings = boundaries.flatMap((item) => parseBoundaryText(item));
      const dataSource = await ensureDistrictBoundaryDataSource(_viewer);
      dataSource.entities.removeAll();
      if (!rings.length) return;
      const allPoints: Cartesian3[] = [];
      rings.forEach((ring, index) => {
        const positions = Cartesian3.fromDegreesArray(ring);
        allPoints.push(...positions);
        dataSource.entities.add({
          id: `district-boundary-${payload.code}-${index}`,
          polygon: {
            hierarchy: positions,
            material: Color.fromCssColorString("rgba(64, 181, 255, 0.18)"),
            outline: false
          },
          polyline: {
            positions,
            width: 3,
            material: new PolylineGlowMaterialProperty({
              color: Color.fromCssColorString("#40b5ff"),
              glowPower: 0.22
            }),
            clampToGround: true
          }
        });
      });
      if (allPoints.length > 0) {
        const sphere = BoundingSphere.fromPoints(allPoints);

        // 中心点：优先使用接口 center，否则用包围球中心
        const centerLng = resp?.data?.center?.lng;
        const centerLat = resp?.data?.center?.lat;
        let labelPosition: Cartesian3 | null = null;
        if (Number.isFinite(centerLng) && Number.isFinite(centerLat)) {
          labelPosition = Cartesian3.fromDegrees(Number(centerLng), Number(centerLat), 0);
        } else {
          const cartographic = _viewer.scene.globe.ellipsoid.cartesianToCartographic(sphere.center);
          if (cartographic) {
            const lon = (cartographic.longitude * 180) / Math.PI;
            const lat = (cartographic.latitude * 180) / Math.PI;
            labelPosition = Cartesian3.fromDegrees(lon, lat, 0);
          }
        }

        if (labelPosition) {
          dataSource.entities.add({
            id: `district-boundary-label-${payload.code}`,
            position: labelPosition,
            label: {
              text: payload.name || payload.code,
              font: "13px sans-serif",
              fillColor: Color.WHITE,
              outlineColor: Color.fromCssColorString("rgba(0,0,0,0.55)"),
              outlineWidth: 3,
              showBackground: true,
              backgroundColor: Color.fromCssColorString("rgba(0, 26, 44, 0.72)"),
              verticalOrigin: VerticalOrigin.BOTTOM,
              pixelOffset: new Cartesian2(0, -10),
              heightReference: HeightReference.CLAMP_TO_GROUND
            }
          });
        }

        _viewer.camera.flyToBoundingSphere(sphere, { duration: 0.9 });
      } else {
        await _viewer.flyTo(dataSource, { duration: 0.9 });
      }
    } catch (_e) {
      clearDistrictBoundary();
    }
  };

  const handleNodeClick = (code: string, name: string, level: DistrictNodeLevel) => {
    activeCode.value = code;
    void locateDistrictBoundary({ code, name, level });
  };

  onMounted(async () => {
    loading.value = true;
    try {
      const resp = await districtTree();
      rawTree.value = Array.isArray(resp?.data) ? resp.data : [];
    } catch (_e) {
      rawTree.value = [];
    } finally {
      loading.value = false;
    }
  });

  onBeforeUnmount(() => {
    const _viewer = options.getViewer?.();
    if (_viewer && districtBoundaryDataSource.value) {
      _viewer.dataSources.remove(districtBoundaryDataSource.value, true);
    }
    districtBoundaryDataSource.value = null;
  });

  return {
    loading,
    keyword,
    activeCode,
    filteredProvinceGroups,
    handleSearch,
    handleReset,
    handleNodeClick
  };
};
