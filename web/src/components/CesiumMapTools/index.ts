import { Viewer, Math as CesiumMath, Cartesian3, Cartographic, HeadingPitchRange } from "cesium";
import { VNode } from "vue";
import { exportSceneAsCanvas } from "../ViewerMap/MapViewer";
import CesiumMeasure from "../ViewerMap/libs/cesium-measure_es6";
import { loadTdtLayers } from "../ViewerMap/utils";
import { useScreenCesiumViewer } from "@/hooks/useScreenCesiumViewer";

/**
 * 图层定义
 */
export interface CesiumMapLayerItem {
    //image
    image?: string;
    //icon class
    iconClass?: string;
    //type
    type: string;
    //name
    name: string;
}


/**
 * 工具条类型定义
 */
export interface CesiumMapToolItem {
    //command
    command: string;
    //icon
    icon: string | VNode;
    //title
    title: string;
    //tooltip
    tooltip: string;
    //click
    click: (_self: CesiumMapToolItem, _viewer?: Viewer) => void;
    //disabled
    disabled: boolean;
    //visible
    visible: boolean;
    layers?: CesiumMapLayerItem[];
}

/**
 * 缩小地图
 * @param _viewer 
 * @returns 
 */
export const zoomIn = (_viewer: Viewer | undefined) => {
    if (!_viewer) return;

    const height = _viewer.camera.positionCartographic?.height ?? 0;
    const step = Math.max(height * 0.2, 50);
    _viewer.camera.zoomIn(step);
}


/**
 * 放大地图
 * @param _viewer 
 * @returns 
 */
export const zoomOut = (_viewer: Viewer | undefined) => {
    if (!_viewer) return;

    const height = _viewer.camera.positionCartographic?.height ?? 0;
    const step = Math.max(height * 0.2, 50);
    _viewer.camera.zoomOut(step);
}

/**
 * 回到初始视图
 * @param _viewer 
 * @returns 
 */
export const resetView = (_viewer: Viewer | undefined) => {
    if (!_viewer) return;

    _viewer.camera.flyHome(0.8);
}


/**
 * 底图切换
 * @param _self 工具项（携带选中的底图类型 layers[0].type）
 * @param _viewer
 * @returns
 */
export const toggleLayers = (_self: CesiumMapToolItem, _viewer: Viewer | undefined) => {
    if (!_viewer) return;

    const type = _self.layers?.[0]?.type;
    if (!type) return;

    // 移除旧底图图层（加载时以 baseMap_ 前缀命名标记）
    const layers = _viewer.imageryLayers;
    for (let i = layers.length - 1; i >= 0; i--) {
        const layer = layers.get(i);
        if (layer.name && layer.name.startsWith('baseMap_')) {
            layers.remove(layer, true);
        }
    }

    if (type === 'ter') {
        // 3D 地形：定位到田块中心点 + 倾斜视角（用户可自行挪到别处）
        const { getFieldCenterBounds } = useScreenCesiumViewer();
        const bounds = getFieldCenterBounds();
        const cam = _viewer.camera;
        if (bounds && bounds.length === 4) {
            const [west, south, east, north] = bounds;
            const centerLon = (west + east) / 2;
            const centerLat = (south + north) / 2;
            const fieldWidthDeg = Math.max(east - west, 0.0005);
            const fieldHeightDeg = Math.max(north - south, 0.0005);
            const range = Math.max(Math.max(fieldWidthDeg, fieldHeightDeg) * 111320 * 1.2, 2500);
            // 相机 lookAt 田块中心点（heading 0 / pitch -45° / range），田块落在倾斜视野中央
            cam.lookAt(
                Cartesian3.fromDegrees(centerLon, centerLat, 0),
                new HeadingPitchRange(0, CesiumMath.toRadians(-45), range)
            );
        } else {
            const pos = cam.positionCartographic as Cartographic | undefined;
            if (pos && Number.isFinite(pos.longitude) && Number.isFinite(pos.latitude)) {
                cam.setView({
                    destination: Cartesian3.fromRadians(pos.longitude, pos.latitude, Math.max(pos.height, 800)),
                    orientation: { heading: cam.heading, pitch: CesiumMath.toRadians(-45), roll: 0 }
                });
            }
        }
    }

    // 加载新底图（地形图 ter 需要天地图 key，高德影像/矢量无需）
    loadTdtLayers(_viewer, import.meta.env.VITE_TDT_ACCESS_KEY, type);
}

/**
 * 量测工具（占位，后续可接入距离/面积量测）
 * @param _viewer
 * @returns
 */
export const measureTool = (_viewer: Viewer | undefined) => {
  if (!_viewer) return;
}

const measureInstanceCache = new WeakMap<Viewer, CesiumMeasure>();

const getMeasureInstance = (_viewer: Viewer) => {
  let instance = measureInstanceCache.get(_viewer);
  if (!instance) {
    instance = new CesiumMeasure(_viewer, { layerName: "measureLayer" });
    measureInstanceCache.set(_viewer, instance);
  }
  return instance;
}

/**
 * 量测面板子项执行（line/area/triangle/coordinate/elevation/clear）
 * @param _self
 * @param _viewer
 */
export const measureAction = (_self: CesiumMapToolItem, _viewer: Viewer | undefined) => {
  if (!_viewer) return;

  const type = _self.layers?.[0]?.type;
  if (!type) return;

  const instance = getMeasureInstance(_viewer);

  switch (type) {
    case "line":
      instance.drawLineMeasureGraphics();
      break;
    case "area":
      instance.drawAreaMeasureGraphics();
      break;
    case "triangle":
      instance.drawTrianglesMeasureGraphics();
      break;
    case "coordinate":
      instance.drawCoordinateMeasureGraphics();
      break;
    case "elevation":
      instance.drawElevationMeasureGraphics();
      break;
    case "clear":
      instance.clear();
      break;
    default:
      break;
  }
}

/**
 * 保存当前场景为本地图片
 * @param _viewer
 * @returns
 */
export const saveScene = (_viewer: Viewer | undefined) => {
  if (!_viewer) return;
  exportSceneAsCanvas(_viewer);
}
