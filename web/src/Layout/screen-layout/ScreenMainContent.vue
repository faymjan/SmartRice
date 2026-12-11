<!--
 * @Author: Xi Weidong
 * @Date: 2026-04-14 20:39:44
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2026-04-14 23:00:42
 * @Description: 
 * @FilePath: \web\src\views\Screen\sandbox-map\Map3DView.vue
-->
<template>
    <div
      class="screen-view relative flex h-full w-full items-center justify-center bg-[#0b1a28] text-[#e6f0ff]"
      :data-initial-field-fit="initialFieldFitState"
      :data-initial-flight-count="initialFlightCount"
      :data-initial-flight-errors="initialFlightErrorCount"
      :data-initial-flight-duration="DIGITAL_PADDY_FLIGHT_DURATION_SECONDS"
      :data-intro-camera-mode="'TRUE_GLOBE'"
      :data-reduced-motion="reducedMotionPreferred ? 'reduce' : 'no-preference'"
      :data-camera-safe-area-right="cameraSafeAreaRightPixels"
      :data-camera-safe-area-ratio="cameraSafeAreaRightRatio.toFixed(4)"
    >
      <viewer-map
        :scene-mode="SceneMode.SCENE3D"
        :is-single-tile-layer="false"
        :show-cesium-info="false"
        :show-hawkeye="true"
        :enable-geo-nav="true"
        @map-init="mapLoadedHandler"
      ></viewer-map>

      <SoilFieldMapPopup
        v-if="popupVisible"
        :id="popupFieldId"
        @close="handlePopupClose"
      />

      <SoilFieldMapContextMenu
        :visible="contextMenuVisible"
        :x="contextMenuX"
        :y="contextMenuY"
        :field-id="contextMenuFieldId"
        :field-name="contextMenuFieldName"
        @edit="handleContextMenuEdit"
        @delete="handleContextMenuDelete"
        @close="hideContextMenu"
      />

      <div v-if="loading && !isDigitalPaddyRoute()" class="loading-overlay absolute inset-0 z-20">
        <div class="loading-card">
          <span class="loading-spinner"></span>
          <span class="loading-text">地图数据加载中...</span>
        </div>
      </div>

      <!-- 进场特效：从黑暗中浮现 + 中心辉光脉冲 + 粒子光点飘散 -->
      <div
        v-if="introOverlayVisible"
        class="intro-fade-overlay pointer-events-none absolute inset-0 z-[15]"
      >
        <div class="intro-glow"></div>
        <div class="intro-particles">
          <span class="intro-particle p1"></span>
          <span class="intro-particle p2"></span>
          <span class="intro-particle p3"></span>
          <span class="intro-particle p4"></span>
          <span class="intro-particle p5"></span>
          <span class="intro-particle p6"></span>
          <span class="intro-particle p7"></span>
          <span class="intro-particle p8"></span>
        </div>
      </div>

      <!-- 飞行完成：中心爆闪 + 光环涟漪扩散 + 锁定准星 -->
      <div
        v-if="flightFlashVisible"
        class="flight-complete-flash pointer-events-none absolute inset-0 z-[16]"
      >
        <div class="flight-flash-core"></div>
        <div class="flight-ripple"></div>
        <div class="flight-ripple flight-ripple--2"></div>
        <div class="flight-ripple flight-ripple--3"></div>
        <div class="flight-lock-reticle">
          <span class="reticle-line reticle-t"></span>
          <span class="reticle-line reticle-b"></span>
          <span class="reticle-line reticle-l"></span>
          <span class="reticle-line reticle-r"></span>
        </div>
      </div>
    </div>
  </template>
  
  <script setup lang="ts">
  import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
  import { useRoute } from 'vue-router';
  import to from 'await-to-js';
  import { ElMessage, ElMessageBox } from 'element-plus';
  import {
    BoundingSphere,
    Cartesian3,
    Color,
    EasingFunction,
    GeoJsonDataSource,
    HeadingPitchRange,
    JulianDate,
    Math as CesiumMath,
    Rectangle,
    SceneMode,
    Viewer
  } from 'cesium';
  import ViewerMap from '@/components/ViewerMap/index.vue';
  import { loadOnlineTerrainData, loadTdtLayers } from '@/components/ViewerMap/utils';
  import { appLogger } from '@/utils/logger';
  import { convertGeojsonCoordsWgs84ToGcj02 } from '@/utils/gcj02';
  import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer';
  import { useLoadSoilFieldDataHook, type SoilFieldBounds } from '@/hooks/useLoadSoilFieldDataHook';
  import { usePlantingPlanPolygonSelectHook } from '@/hooks/usePlantingPlanPolygonSelectHook';
  import { useDigitalPaddyFieldDrawHook } from '@/hooks/useDigitalPaddyFieldDrawHook';
  import { useDigitalPaddyFieldVertexEditHook } from '@/hooks/useDigitalPaddyFieldVertexEditHook';
  import { usePrescriptionAoiBoxSelectHook } from '@/hooks/usePrescriptionAoiBoxSelectHook';
  import { usePrescriptionMapLayerHook } from '@/views/Screen/prescription-gen/hooks/usePrescriptionMapLayerHook';
  import { useWmsLayerManagerHook } from '@/hooks/useWmsLayerManagerHook';
  import { deleteSoilField } from '@/api/business/soil-field';
  import SoilFieldMapPopup from './SoilFieldMapPopup.vue';
  import SoilFieldMapContextMenu from './SoilFieldMapContextMenu.vue';
  import EventBus, {
    type PaddyConditionLayerChangePayload,
    EventType,
    type DigitalPaddyFieldMapSelectPayload,
    type DigitalPaddySoilFieldLayerVisiblePayload,
    type PlantingPlanHighlightFieldsPayload,
    type PrescriptionInputTileLoadPayload,
    type PrescriptionInputVisiblePayload,
    type PrescriptionMapLayerLoadPayload,
    type PrescriptionMapLayerVisiblePayload
  } from '@/utils/event-bus';
  import { isSameFieldId, normalizeFieldId } from '@/utils/field-id';
  import { useFarmStore } from '@/store/modules/farm';
  import { SCREEN_SIDE_PANEL_WIDTH } from '@/views/Screen/constants/panel-layout';
  
  defineEmits<{
    (e: 'toggleLayers', viewer: Viewer): void;
  }>();
  
  const { setScreenViewer, getScreenViewer, setFieldPopupAnchor, setFieldCenterBounds } = useScreenCesiumViewer();
  const route = useRoute();
  const farmStore = useFarmStore();
  const farmBoundaryDataSource = new GeoJsonDataSource('activeFarmBoundaryDataSource');
  let locatableFieldBounds: SoilFieldBounds | null = null;
  let locatableFieldLoadComplete = false;
  let initialFarmFlyCompleted = false;
  let initialFarmFlyInProgress = false;
  let digitalPaddyRouteEntry = 0;
  let introViewStartedAt = 0;
  // 首入动画节奏（合计约 7 秒）：
  //   地球视角停留 → 高空缓慢旋转定位到目标经度 → 缓慢下降锁定田块范围。
  const DIGITAL_PADDY_INTRO_HOLD_MILLISECONDS = 1_000;
  const DIGITAL_PADDY_GLOBE_SPIN_DURATION_SECONDS = 3.0;
  const DIGITAL_PADDY_FLIGHT_DURATION_SECONDS = 3.0;
  const DIGITAL_PADDY_INTRO_TILE_TIMEOUT_MILLISECONDS = 2_500;
  const DIGITAL_PADDY_GLOBE_INTRO_LONGITUDE = 35;
  const DIGITAL_PADDY_GLOBE_INTRO_LATITUDE = 20;
  const DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS = 15_000_000;
  const initialFlightCount = ref(0);
  const initialFlightErrorCount = ref(0);
  const reducedMotionPreferred = ref(false);
  const introOverlayVisible = ref(true);
  const flightFlashVisible = ref(false);
  const cameraSafeAreaRightPixels = ref(0);
  const cameraSafeAreaRightRatio = ref(0);
  const initialFieldFitState = ref<
    'PENDING' | 'INTRO' | 'WAITING_FOR_FIELDS' | 'FLYING' | 'COMPLETE' | 'REDUCED' |
    'CANCELLED' | 'EMPTY_FALLBACK' | 'FAILED'
  >('PENDING');

  const loadFarmBoundary = async () => {
    farmBoundaryDataSource.entities.removeAll();
    const raw = farmStore.activeFarm?.boundaryGeojson;
    if (!raw || farmStore.activeFarm?.boundaryStatus !== 'VALID') return false;
    try {
      const geometry = typeof raw === 'string' ? JSON.parse(raw) : raw;
      // WGS84 → GCJ-02：农场边界同步偏移以对齐高德底图
      if (geometry?.coordinates) {
        geometry.coordinates = convertGeojsonCoordsWgs84ToGcj02(geometry.coordinates);
      }
      await farmBoundaryDataSource.process({
        type: 'FeatureCollection',
        features: [{ type: 'Feature', properties: { kind: 'farm_boundary' }, geometry }]
      } as any, {
        stroke: Color.fromCssColorString('#6fc9ff').withAlpha(0.72),
        fill: Color.fromCssColorString('#6fc9ff').withAlpha(0.025),
        strokeWidth: 2,
        clampToGround: true
      });
      return true;
    } catch (error) {
      appLogger.error('Farm Boundary 加载失败', error);
      return false;
    }
  };
  const {
    switchLayerByName: switchPaddyConditionWmsLayerByName,
    removeActiveLayer: removePaddyConditionWmsLayer
  } = useWmsLayerManagerHook({
    url: `${import.meta.env.VITE_BASE_API || '/api'}/business/paddy-condition/wms`,
    namespace: 'paddy_condition'
  });
  const popupVisible = ref(false);
  const popupFieldId = ref<string | null>(null);
  const contextMenuVisible = ref(false);
  const contextMenuX = ref(0);
  const contextMenuY = ref(0);
  const contextMenuFieldId = ref<string | null>(null);
  const contextMenuFieldName = ref('');
  const {
    loading,
    getSoilFieldDataSource,
    loadSoilFieldData,
    setupClickInteraction,
    destroyClickInteraction,
    clearSelectedHighlight,
    selectFieldById,
    highlightFieldsByIds,
    clearPlanFieldHighlights,
    setPrescriptionPresentation
  } = useLoadSoilFieldDataHook({
    onEntityClick: ({ id, entity }) => {
      hideContextMenu();
      handleFieldEntityClick(id, entity);
      const fieldId = normalizeFieldId(id);
      if (fieldId) {
        EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, { fieldId });
      }
    },
    onEntityContextMenu: ({ id, name, screenPosition }) => {
      hidePopup();
      const viewer = getScreenViewer();
      if (!viewer) return;
      const rect = viewer.scene.canvas.getBoundingClientRect();
      contextMenuX.value = rect.left + screenPosition.x;
      contextMenuY.value = rect.top + screenPosition.y;
      contextMenuFieldId.value = normalizeFieldId(id);
      contextMenuFieldName.value = name;
      contextMenuVisible.value = true;
    },
    onEntityUnselect: () => {
      hidePopup();
      hideContextMenu();
    }
  });

  /** 与地图点击空白 / 二次点击取消选中一致：去多边形高亮并关闭弹窗 */
  const handleDigitalPaddyFieldMapClear = () => {
    clearSelectedHighlight();
    hidePopup();
    hideContextMenu();
  };

  /** 新增/变更田块后：重拉 GeoJSON 数据源（与侧栏列表 reload 同步） */
  const handleDigitalPaddySoilFieldListReload = async () => {
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR);
    const loadResult = await loadSoilFieldData();
    locatableFieldBounds = loadResult.bounds;
    if (locatableFieldBounds) setFieldCenterBounds([...locatableFieldBounds] as [number, number, number, number]);
    locatableFieldLoadComplete = true;
    void fitInitialDigitalPaddyFieldView();
  };

  /**
   * 数字稻田列表选中：与地图点击一致（高亮 + 弹窗），并自动 flyTo 到该田块多边形可视范围。
   * （地图直接点选田块不经过本函数，因此不会在已有视域上强制再飞一次。）
   */
  const handleDigitalPaddySoilFieldLayerVisible = (payload: DigitalPaddySoilFieldLayerVisiblePayload) => {
    getSoilFieldDataSource().show = Boolean(payload?.visible);
  };

  const handlePaddyConditionLayerChange = (payload: PaddyConditionLayerChangePayload) => {
    const viewer = getScreenViewer();
    // Viewer 尚未就绪时暂存选择，避免专题图层请求被静默丢弃（刷新后才有图的现象）。
    if (!viewer) {
      pendingPaddyLayer = payload ?? null;
      return;
    }
    const layerName = String(payload?.layerName || '').trim();
    switchPaddyConditionWmsLayerByName(viewer, layerName, payload.styleName || '', payload.bbox);
  };

  const handleDigitalPaddyFieldMapSelect = async (payload: DigitalPaddyFieldMapSelectPayload) => {
    const fieldId = normalizeFieldId(payload?.fieldId);
    if (!fieldId) {
      clearSelectedHighlight();
      hidePopup();
      return;
    }
    const entity = selectFieldById(fieldId);
    if (!entity) {
      clearSelectedHighlight();
      hidePopup();
      return;
    }
    const isAlreadyActive =
      popupVisible.value && isSameFieldId(popupFieldId.value, fieldId);
    if (!isAlreadyActive) {
      handleFieldEntityClick(fieldId, entity);
    }
    const viewer = getScreenViewer();
    if (!viewer || isAlreadyActive) return;
    try {
      await viewer.flyTo(entity, {
        duration: 1.35,
        offset: new HeadingPitchRange(
          CesiumMath.toRadians(0),
          CesiumMath.toRadians(-52),
          0
        )
      });
    } catch (e) {
      appLogger.warn('数字稻田::列表选中::flyTo 田块失败', e);
    }
  };
  
  const getViewer = () => getScreenViewer();

  const plantingPlanPolygonSelect = usePlantingPlanPolygonSelectHook(getViewer);
  const digitalPaddyFieldDraw = useDigitalPaddyFieldDrawHook(getViewer);
  const digitalPaddyFieldVertexEdit = useDigitalPaddyFieldVertexEditHook(getViewer);
  const prescriptionAoiBoxSelect = usePrescriptionAoiBoxSelectHook(getViewer);
  const prescriptionMapLayer = usePrescriptionMapLayerHook(getViewer);

  const handlePrescriptionMapLayerLoad = (payload: PrescriptionMapLayerLoadPayload) => {
    void prescriptionMapLayer.loadLayer(payload.taskId).then((loaded) => {
      if (!loaded && !prescriptionMapLayer.activeTaskId.value) {
        setPrescriptionPresentation(false);
        return;
      }
      if (prescriptionMapLayer.activeTaskId.value !== payload.taskId) return;
      const m3m = loaded && prescriptionMapLayer.activeAlgorithmMode.value === 'uav_multispectral';
      setPrescriptionPresentation(m3m, { boundariesVisible: true, labelsVisible: false });
      if (m3m) { hidePopup(); hideContextMenu(); }
    });
  };

  const handlePrescriptionMapLayerVisible = (payload: PrescriptionMapLayerVisiblePayload) => {
    prescriptionMapLayer.setVisible(payload.visible, payload.layerKind)
  };

  const handlePrescriptionMapLayerRemove = () => {
    prescriptionMapLayer.removeLayer();
    setPrescriptionPresentation(false);
  };

  const handlePrescriptionFieldPresentation = (payload: { boundariesVisible: boolean; labelsVisible: boolean }) => {
    if (prescriptionMapLayer.activeAlgorithmMode.value === 'uav_multispectral')
      setPrescriptionPresentation(true, payload);
  };

  const handlePrescriptionBasemapVisible = (payload: { visible: boolean }) => {
    prescriptionMapLayer.setBasemapVisible(payload.visible);
  };

  const handlePrescriptionInputTileLoad = (payload: PrescriptionInputTileLoadPayload) => {
    void (async () => {
      const viewer = getScreenViewer();
      if (!viewer || !payload?.tileUrl || !payload?.bounds) return;
      const show = payload.visible !== false;
      const ok = await prescriptionMapLayer.loadInputTileLayer(
        viewer,
        payload.tileUrl,
        payload.bounds,
        { show, alpha: payload.algorithmMode === 'uav_multispectral' ? 0.35 : undefined,
          algorithmMode: payload.algorithmMode }
      );
      if (!ok) return;
      prescriptionMapLayer.loadInputExtent(viewer, payload.bounds);
      prescriptionMapLayer.setInputExtentVisible(payload.visible !== false);
      if (!show || prescriptionMapLayer.activeAlgorithmMode.value === 'uav_multispectral') return;
      const [w, s, e, n] = payload.bounds;
      viewer.camera.flyTo({
        destination: Rectangle.fromDegrees(w, s, e, n),
        duration: 0.9
      });
    })();
  };

  const handlePrescriptionInputTileVisible = (payload: PrescriptionInputVisiblePayload) => {
    prescriptionMapLayer.setInputTileVisible(Boolean(payload?.visible));
  };

  const handlePrescriptionInputExtentVisible = (payload: PrescriptionInputVisiblePayload) => {
    prescriptionMapLayer.setInputExtentVisible(Boolean(payload?.visible));
  };

  const handlePrescriptionInputLayerRemove = () => {
    prescriptionMapLayer.removeInputLayers();
  };

  const handlePlantingPlanHighlightFields = (payload: PlantingPlanHighlightFieldsPayload) => {
    const ids = (payload?.fieldIds || []).filter(Boolean)
    if (!ids.length) {
      clearPlanFieldHighlights()
      return
    }
    highlightFieldsByIds(ids)
  }

  const extractEntityAnchor = (entity: any) => {
    const hierarchy = entity?.polygon?.hierarchy?.getValue?.(JulianDate.now());
    const positions = hierarchy?.positions;
    if (!positions || !positions.length) return null;
    const sphere = BoundingSphere.fromPoints(positions);
    return sphere.center;
  };

  const hidePopup = () => {
    popupVisible.value = false;
    popupFieldId.value = null;
    setFieldPopupAnchor(undefined);
  };

  const hideContextMenu = () => {
    contextMenuVisible.value = false;
    contextMenuFieldId.value = null;
    contextMenuFieldName.value = '';
  };

  const formatFieldCode = (id?: string | number | null) => {
    const fieldId = normalizeFieldId(id);
    if (!fieldId) return '--';
    return fieldId;
  };

  const handleContextMenuEdit = () => {
    const fieldId = contextMenuFieldId.value;
    hideContextMenu();
    if (!fieldId) return;
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_EDIT, { fieldId });
  };

  const handleContextMenuDelete = async () => {
    const fieldId = contextMenuFieldId.value;
    const fieldName = contextMenuFieldName.value || '未命名田块';
    const fieldCode = formatFieldCode(fieldId);
    hideContextMenu();
    if (!fieldId) return;

    try {
      await ElMessageBox.confirm(
        `是否确认删除名称为${fieldName}，编号为${fieldCode}的地块？`,
        '提示',
        { type: 'warning' }
      );
      const [err, res] = await to(deleteSoilField(fieldId));
      if (err) {
        ElMessage.error(err.message || '删除失败');
        return;
      }
      if (res && String(res.code) === '200') {
        ElMessage.success('删除成功');
        EventBus.emit(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD);
      }
    } catch {
      // 用户取消
    }
  };

  const handleDocumentPointerDown = (event: MouseEvent) => {
    if (!contextMenuVisible.value) return;
    const target = event.target as HTMLElement | null;
    if (target?.closest('.soil-field-map-context-menu')) return;
    hideContextMenu();
  };

  watch(contextMenuVisible, (visible) => {
    if (visible) {
      document.addEventListener('mousedown', handleDocumentPointerDown, true);
      document.addEventListener('keydown', handleContextMenuEscape);
    } else {
      document.removeEventListener('mousedown', handleDocumentPointerDown, true);
      document.removeEventListener('keydown', handleContextMenuEscape);
    }
  });

  const handleContextMenuEscape = (event: KeyboardEvent) => {
    if (event.key === 'Escape') hideContextMenu();
  };

  const handlePopupClose = () => {
    clearSelectedHighlight();
    hidePopup();
    /** 通知数字稻田侧栏：与地图取消选中一致，同步清空列表行高亮 */
    EventBus.emit(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR);
  };

  const handleFieldEntityClick = async (id: number | string | null, entity: any) => {
    if (!id) {
      hidePopup();
      return;
    }
    const fieldId = normalizeFieldId(id);
    if (!fieldId) {
      hidePopup();
      return;
    }
    const anchor = extractEntityAnchor(entity);
    if (!anchor) {
      hidePopup();
      return;
    }
    setFieldPopupAnchor(anchor);
    popupFieldId.value = fieldId;
    popupVisible.value = true;
  };

  
  const flyToShanghaiGlobal = (viewer: Viewer) => {
      // 上海市大致边界框（WGS84，经纬度），用于初始化“全局范围”视域
      const shanghaiRectangle = Rectangle.fromDegrees(120.85, 30.65, 122.15, 31.90);
      viewer.camera.cancelFlight();
      viewer.camera.setView({
          destination: shanghaiRectangle,
      });
      // setView 不会主动请求渲染，按需渲染场景下必须显式触发一次，
      // 否则切换过来时画面仍停留在上一路由的相机位置。
      viewer.scene.requestRender();
  };

  /**
   * 地图 Viewer 就绪前（Cesium 初始化 + 底图挂载需要数秒），路由切换与图层选择
   * 拿不到 viewer 会静默丢弃，导致"切过去视角不对 / 点了专题没有反应，必须刷新"。
   * 这里把未就绪时的意图暂存，等 mapLoadedHandler 注册 viewer 后再统一补做。
   */
  type PendingMapIntent = 'DIGITAL_PADDY_INTRO' | 'SHANGHAI_GLOBAL' | null
  let pendingRouteIntent: PendingMapIntent = null
  let pendingPaddyLayer: PaddyConditionLayerChangePayload | null = null

  const applyPendingMapIntent = (viewer: Viewer) => {
    if (pendingRouteIntent === 'SHANGHAI_GLOBAL') {
      flyToShanghaiGlobal(viewer)
    }
    pendingRouteIntent = null
    if (pendingPaddyLayer) {
      const next = pendingPaddyLayer
      pendingPaddyLayer = null
      switchPaddyConditionWmsLayerByName(viewer, next.layerName, next.styleName || '', next.bbox)
    }
  }

  const isDigitalPaddyRoute = () => route.path === '/screen/digital-paddy';

  const prefersReducedMotion = () =>
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /**
   * Camera-only true-globe intro. Starting west of China makes the single
   * Cesium flight visibly orient the spherical Earth toward East China while
   * continuously descending to the valid-field extent. This is neither a Farm
   * boundary nor an eligibility scope and is never persisted as geometry.
   */
  const showDigitalPaddyIntroView = (viewer: Viewer) => {
    viewer.camera.cancelFlight();
    viewer.camera.setView({
      destination: Cartesian3.fromDegrees(
        DIGITAL_PADDY_GLOBE_INTRO_LONGITUDE,
        DIGITAL_PADDY_GLOBE_INTRO_LATITUDE,
        DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS
      ),
      orientation: {
        heading: 0,
        pitch: CesiumMath.toRadians(-90),
        roll: 0
      }
    });
    viewer.scene.requestRender();
    introViewStartedAt = Date.now();
    initialFieldFitState.value = 'INTRO';
  };

  const waitForDigitalPaddyIntroTiles = async (viewer: Viewer, routeEntry: number) => {
    const waitStartedAt = Date.now();
    // 相机 setView 后，至少让 Cesium 完成两个渲染周期再判断 tilesLoaded，
    // 避免请求尚未进入队列时读取到瞬时 true。
    await new Promise<void>((resolve) => window.setTimeout(resolve, 160));
    while (routeEntry === digitalPaddyRouteEntry && isDigitalPaddyRoute() && !viewer.isDestroyed()) {
      if (viewer.scene.globe.tilesLoaded) return true;
      if (Date.now() - waitStartedAt >= DIGITAL_PADDY_INTRO_TILE_TIMEOUT_MILLISECONDS) return true;
      await new Promise<void>((resolve) => window.setTimeout(resolve, 80));
    }
    return false;
  };

  const beginDigitalPaddyRouteEntry = (viewer: Viewer) => {
    digitalPaddyRouteEntry += 1;
    initialFarmFlyCompleted = false;
    initialFarmFlyInProgress = false;
    introOverlayVisible.value = true;
    flightFlashVisible.value = false;
    reducedMotionPreferred.value = prefersReducedMotion();
    showDigitalPaddyIntroView(viewer);
    void fitInitialDigitalPaddyFieldView();
  };

  /**
   * 将右侧业务面板作为相机不可用区域，在同一个最终 Rectangle 中完成缩放和偏心。
   * 该 Rectangle 只服务 Camera View，不持久化，也不代表 Farm boundary。
   */
  const createDigitalPaddySafeAreaDestination = (viewer: Viewer, bounds: SoilFieldBounds) => {
    const [west, south, east, north] = bounds;
    const canvasWidth = Math.max(viewer.scene.canvas.clientWidth, 1);
    const rightOverlayPixels = Math.min(SCREEN_SIDE_PANEL_WIDTH + 28, canvasWidth * 0.36);
    const rightOverlayRatio = rightOverlayPixels / canvasWidth;
    const usableWidthRatio = Math.max(0.64, 1 - rightOverlayRatio);

    const fieldWidth = Math.max(east - west, 0.000_001);
    const fieldHeight = Math.max(north - south, 0.000_001);
    const paddedWidth = fieldWidth + Math.max(fieldWidth * 0.16, 0.004);
    const paddedHeight = fieldHeight + Math.max(fieldHeight * 0.2, 0.004);
    const destinationWidth = paddedWidth / usableWidthRatio;
    const centerLongitude = (west + east) / 2 + (destinationWidth * rightOverlayRatio) / 2;
    const centerLatitude = (south + north) / 2;

    cameraSafeAreaRightPixels.value = Math.round(rightOverlayPixels);
    cameraSafeAreaRightRatio.value = rightOverlayRatio;
    return Rectangle.fromDegrees(
      Math.max(-180, centerLongitude - destinationWidth / 2),
      Math.max(-90, centerLatitude - paddedHeight / 2),
      Math.min(180, centerLongitude + destinationWidth / 2),
      Math.min(90, centerLatitude + paddedHeight / 2)
    );
  };

  /** 把 camera.flyTo 包成 Promise，并统一区分自然完成与被打断。 */
  const flyCameraOnce = (viewer: Viewer, options: Record<string, unknown>) =>
    new Promise<'COMPLETE' | 'CANCELLED'>((resolve) => {
      try {
        viewer.camera.flyTo({
          ...options,
          complete: () => resolve('COMPLETE'),
          cancel: () => resolve('CANCELLED')
        });
      } catch {
        resolve('CANCELLED');
      }
    });

  /**
   * 首入镜头分两段完成，总时长约 6.2 秒（不含地球视角停留）：
   *   1) 高空（15,000 km）沿目标经度缓慢转向 + 画面轻微转动 → 视觉上的"地球旋转"；
   *   2) 由高空平缓下降并把画面转正 → "慢慢锁定到田块中心"。
   * 两段均使用 QUADRATIC_IN_OUT：起步与收尾都平缓，避免首段速度过快造成"一闪而过"。
   */
  const runInitialFieldFlight = async (viewer: Viewer, destination: Rectangle, routeEntry: number) => {
    const stillValid = () =>
      routeEntry === digitalPaddyRouteEntry && isDigitalPaddyRoute() && !viewer.isDestroyed();

    const settleFlight = (ok: boolean, state: 'COMPLETE' | 'CANCELLED' | 'FAILED') => {
      initialFarmFlyInProgress = false;
      if (ok && state !== 'FAILED') initialFarmFlyCompleted = true;
      if (stillValid()) initialFieldFitState.value = state;
      if (ok && state === 'COMPLETE') {
        introOverlayVisible.value = false;
        flightFlashVisible.value = true;
        window.setTimeout(() => { flightFlashVisible.value = false; }, 1600);
      }
      return ok && state === 'COMPLETE';
    };

    try {
      // 第一段：高空转向（地球旋转）
      const center = Rectangle.center(destination);
      const spin = await flyCameraOnce(viewer, {
        destination: Cartesian3.fromDegrees(
          CesiumMath.toDegrees(center.longitude),
          CesiumMath.toDegrees(center.latitude),
          DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS
        ),
        orientation: {
          heading: CesiumMath.toRadians(45),
          pitch: CesiumMath.toRadians(-90),
          roll: 0
        },
        duration: DIGITAL_PADDY_GLOBE_SPIN_DURATION_SECONDS,
        easingFunction: EasingFunction.QUADRATIC_IN_OUT
      });
      if (spin !== 'COMPLETE' || !stillValid()) return settleFlight(false, 'CANCELLED');

      // 第二段：下降并锁定田块范围
      const descent = await flyCameraOnce(viewer, {
        destination,
        duration: DIGITAL_PADDY_FLIGHT_DURATION_SECONDS,
        maximumHeight: DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS,
        easingFunction: EasingFunction.QUADRATIC_IN_OUT
      });
      if (descent !== 'COMPLETE' || !stillValid()) return settleFlight(false, 'CANCELLED');

      viewer.scene.requestRender();
      return settleFlight(true, 'COMPLETE');
    } catch (error) {
      initialFlightErrorCount.value += 1;
      appLogger.error('数字稻田::首次进入::Camera flyTo 失败', error);
      return settleFlight(false, 'FAILED');
    }
  };

  /**
   * 每次真正进入数字稻田 route 仅执行一次。范围来自可安全渲染的正式 Field，
   * 不持久化、不写回 Farm，也不代表长江农场权威边界。
   */
  const fitInitialDigitalPaddyFieldView = async () => {
      if (initialFarmFlyCompleted || initialFarmFlyInProgress || !isDigitalPaddyRoute()) return false;
      const viewer = getScreenViewer();
      if (!viewer || viewer.isDestroyed()) return false;
      if (!locatableFieldBounds) {
        if (locatableFieldLoadComplete) {
          // Camera-only fail-safe. It does not create or imply a Farm boundary.
          initialFarmFlyCompleted = true;
          viewer.camera.setView({
            destination: Cartesian3.fromDegrees(121.5, 31.62, 180_000),
            orientation: {
              heading: 0,
              pitch: CesiumMath.toRadians(-90),
              roll: 0
            }
          });
          viewer.scene.requestRender();
          initialFieldFitState.value = 'EMPTY_FALLBACK';
          return false;
        }
        initialFieldFitState.value = 'WAITING_FOR_FIELDS';
        return false;
      }
      const destination = createDigitalPaddySafeAreaDestination(viewer, locatableFieldBounds);
      const routeEntry = digitalPaddyRouteEntry;
      reducedMotionPreferred.value = prefersReducedMotion();
      initialFarmFlyInProgress = true;

      if (!(await waitForDigitalPaddyIntroTiles(viewer, routeEntry))) {
        initialFarmFlyInProgress = false;
        return false;
      }
      const introElapsed = Math.max(0, Date.now() - introViewStartedAt);
      const remainingIntro = Math.max(0, DIGITAL_PADDY_INTRO_HOLD_MILLISECONDS - introElapsed);
      if (remainingIntro > 0) {
        await new Promise<void>((resolve) => window.setTimeout(resolve, remainingIntro));
      }
      if (routeEntry !== digitalPaddyRouteEntry || !isDigitalPaddyRoute() || viewer.isDestroyed()) {
        initialFarmFlyInProgress = false;
        return false;
      }

      initialFlightCount.value += 1;
      if (reducedMotionPreferred.value) {
        viewer.camera.setView({ destination });
        viewer.scene.requestRender();
        initialFarmFlyInProgress = false;
        initialFarmFlyCompleted = true;
        initialFieldFitState.value = 'REDUCED';
        return true;
      }

      initialFieldFitState.value = 'FLYING';
      return await runInitialFieldFlight(viewer, destination, routeEntry);
  };
  
  const mapLoadedHandler = async (viewer: Viewer, sceneMode: SceneMode) => {
      setScreenViewer(viewer);
      // 先挂载真实底图，再进入真实地球视角；避免首帧暴露无图层的灰色地球。
      loadTdtLayers(viewer, import.meta.env.VITE_TDT_ACCESS_KEY, 'img');
      // 通用空间工具保持上海服务域初始视图；数字稻田从地球视角连续飞入 Field extent。
      if (isDigitalPaddyRoute()) beginDigitalPaddyRouteEntry(viewer);
      else flyToShanghaiGlobal(viewer);
      // 补做 Viewer 就绪前被暂存的路由/图层意图
      applyPendingMapIntent(viewer);
      appLogger.debug('mapLoadedHandler:: sceneMode=', sceneMode);
      loadOnlineTerrainData(viewer /*,'/map-server/sh-terrain-tiles/'*/);
      //加载数据源
      viewer.dataSources.add(farmBoundaryDataSource);
      viewer.dataSources.add(getSoilFieldDataSource());
      setupClickInteraction(viewer);
      await loadFarmBoundary();
      const loadResult = await loadSoilFieldData();
      locatableFieldBounds = loadResult.bounds;
      if (locatableFieldBounds) setFieldCenterBounds([...locatableFieldBounds] as [number, number, number, number]);
      locatableFieldLoadComplete = true;
      await fitInitialDigitalPaddyFieldView();
  };

  watch(
    () => route.path,
    (path, previousPath) => {
      const viewer = getScreenViewer();
      if (path === '/screen/digital-paddy' && previousPath !== '/screen/digital-paddy') {
        if (viewer) beginDigitalPaddyRouteEntry(viewer);
        else pendingRouteIntent = 'DIGITAL_PADDY_INTRO';
        return;
      }
      if (previousPath === '/screen/digital-paddy' && path !== '/screen/digital-paddy') {
        digitalPaddyRouteEntry += 1;
        initialFarmFlyInProgress = false;
        initialFarmFlyCompleted = false;
        initialFieldFitState.value = 'PENDING';
        viewer?.camera.cancelFlight();
      }
      if (path === '/screen/full-area-paddy-condition') {
        if (viewer) flyToShanghaiGlobal(viewer);
        else pendingRouteIntent = 'SHANGHAI_GLOBAL';
      }
    }
  );

  onMounted(() => {
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, handleDigitalPaddyFieldMapClear);
    EventBus.on(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, handleDigitalPaddyFieldMapSelect);
    EventBus.on(EventType.DIGITAL_PADDY_SOIL_FIELD_LAYER_VISIBLE, handleDigitalPaddySoilFieldLayerVisible);
    EventBus.on(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, handleDigitalPaddySoilFieldListReload);
    EventBus.on(EventType.PADDY_CONDITION_LAYER_CHANGE, handlePaddyConditionLayerChange);
    plantingPlanPolygonSelect.mount();
    digitalPaddyFieldDraw.mount();
    digitalPaddyFieldVertexEdit.mount();
    prescriptionAoiBoxSelect.mount();
    EventBus.on(EventType.PRESCRIPTION_MAP_LAYER_LOAD, handlePrescriptionMapLayerLoad);
    EventBus.on(EventType.PRESCRIPTION_MAP_LAYER_VISIBLE, handlePrescriptionMapLayerVisible);
    EventBus.on(EventType.PRESCRIPTION_MAP_LAYER_REMOVE, handlePrescriptionMapLayerRemove);
    EventBus.on(EventType.PRESCRIPTION_FIELD_PRESENTATION, handlePrescriptionFieldPresentation);
    EventBus.on(EventType.PRESCRIPTION_BASEMAP_VISIBLE, handlePrescriptionBasemapVisible);
    EventBus.on(EventType.PRESCRIPTION_INPUT_TILE_LOAD, handlePrescriptionInputTileLoad);
    EventBus.on(EventType.PRESCRIPTION_INPUT_TILE_VISIBLE, handlePrescriptionInputTileVisible);
    EventBus.on(EventType.PRESCRIPTION_INPUT_EXTENT_VISIBLE, handlePrescriptionInputExtentVisible);
    EventBus.on(EventType.PRESCRIPTION_INPUT_LAYER_REMOVE, handlePrescriptionInputLayerRemove);
    EventBus.on(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, handlePlantingPlanHighlightFields);
  });

  onBeforeUnmount(() => {
    // Invalidate every pending intro/fit continuation before Viewer teardown.
    digitalPaddyRouteEntry += 1;
    hideContextMenu();
    document.removeEventListener('mousedown', handleDocumentPointerDown, true);
    document.removeEventListener('keydown', handleContextMenuEscape);
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR, handleDigitalPaddyFieldMapClear);
    EventBus.off(EventType.DIGITAL_PADDY_FIELD_MAP_SELECT, handleDigitalPaddyFieldMapSelect);
    EventBus.off(EventType.DIGITAL_PADDY_SOIL_FIELD_LAYER_VISIBLE, handleDigitalPaddySoilFieldLayerVisible);
    EventBus.off(EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD, handleDigitalPaddySoilFieldListReload);
    EventBus.off(EventType.PADDY_CONDITION_LAYER_CHANGE, handlePaddyConditionLayerChange);
    plantingPlanPolygonSelect.unmount();
    digitalPaddyFieldDraw.unmount();
    digitalPaddyFieldVertexEdit.unmount();
    prescriptionAoiBoxSelect.unmount();
    EventBus.off(EventType.PRESCRIPTION_MAP_LAYER_LOAD, handlePrescriptionMapLayerLoad);
    EventBus.off(EventType.PRESCRIPTION_MAP_LAYER_VISIBLE, handlePrescriptionMapLayerVisible);
    EventBus.off(EventType.PRESCRIPTION_MAP_LAYER_REMOVE, handlePrescriptionMapLayerRemove);
    EventBus.off(EventType.PRESCRIPTION_FIELD_PRESENTATION, handlePrescriptionFieldPresentation);
    EventBus.off(EventType.PRESCRIPTION_BASEMAP_VISIBLE, handlePrescriptionBasemapVisible);
    EventBus.off(EventType.PRESCRIPTION_INPUT_TILE_LOAD, handlePrescriptionInputTileLoad);
    EventBus.off(EventType.PRESCRIPTION_INPUT_TILE_VISIBLE, handlePrescriptionInputTileVisible);
    EventBus.off(EventType.PRESCRIPTION_INPUT_EXTENT_VISIBLE, handlePrescriptionInputExtentVisible);
    EventBus.off(EventType.PRESCRIPTION_INPUT_LAYER_REMOVE, handlePrescriptionInputLayerRemove);
    EventBus.off(EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS, handlePlantingPlanHighlightFields);
    clearPlanFieldHighlights();
    prescriptionMapLayer.removeLayer();
    setPrescriptionPresentation(false);
    prescriptionMapLayer.removeInputLayers();
    const viewer = getScreenViewer();
    viewer?.camera.cancelFlight();
    removePaddyConditionWmsLayer(viewer);
    setFieldPopupAnchor(undefined);
    setScreenViewer(undefined);
    destroyClickInteraction();
  });
  
  </script>
  
  <style scoped lang="scss">
  .loading-overlay {
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(8, 22, 36, 0.58);
    backdrop-filter: blur(2px);
  }

  .loading-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    padding: 18px 22px;
    border-radius: 10px;
    background: rgba(10, 28, 42, 0.72);
    border: 1px solid rgba(111, 201, 255, 0.35);
    box-shadow: 0 0 20px rgba(71, 201, 255, 0.2);
  }

  .loading-spinner {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    border: 3px solid rgba(111, 201, 255, 0.25);
    border-top-color: rgba(111, 201, 255, 0.95);
    animation: spin 0.9s linear infinite;
  }

  .loading-text {
    font-size: 14px;
    color: #d7efff;
    letter-spacing: 0.6px;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  /* 进场特效：从黑暗中浮现 + 中心辉光脉冲 */
  .intro-fade-overlay {
    background: #050a12;
    animation: introFadeOut 1.8s cubic-bezier(0.4, 0, 0.2, 1) forwards;
    overflow: hidden;
  }

  @keyframes introFadeOut {
    0%   { opacity: 1; }
    55%  { opacity: 0.9; }
    100% { opacity: 0; visibility: hidden; }
  }

  .intro-glow {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 70vmin;
    height: 70vmin;
    margin-left: -35vmin;
    margin-top: -35vmin;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(96, 210, 255, 0.32) 0%, rgba(40, 130, 210, 0.14) 35%, transparent 70%);
    animation: introGlowPulse 1.8s ease-out forwards;
  }

  @keyframes introGlowPulse {
    0%   { opacity: 0; transform: scale(0.5); }
    35%  { opacity: 1; transform: scale(1); }
    100% { opacity: 0; transform: scale(1.6); }
  }

  /* 飞行完成：中心爆闪 + 光环涟漪扩散 */
  .flight-complete-flash {
    overflow: hidden;
    background: radial-gradient(ellipse at center, rgba(160, 230, 255, 0.5) 0%, rgba(255, 255, 255, 0.16) 45%, transparent 75%);
    animation: flightFlash 0.9s ease-out forwards;
  }

  @keyframes flightFlash {
    0%   { opacity: 0; }
    18%  { opacity: 1; }
    100% { opacity: 0; }
  }

  .flight-flash-core {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 120vmin;
    height: 120vmin;
    margin-left: -60vmin;
    margin-top: -60vmin;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(255, 255, 255, 0.9) 0%, rgba(140, 220, 255, 0.45) 25%, transparent 65%);
    animation: flashCore 0.9s ease-out forwards;
  }

  @keyframes flashCore {
    0%   { opacity: 0; transform: scale(0.2); }
    22%  { opacity: 1; transform: scale(0.55); }
    100% { opacity: 0; transform: scale(1.15); }
  }

  .flight-ripple {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 30vmin;
    height: 30vmin;
    margin-left: -15vmin;
    margin-top: -15vmin;
    border-radius: 50%;
    border: 2px solid rgba(150, 225, 255, 0.85);
    box-shadow: 0 0 24px rgba(120, 210, 255, 0.6), inset 0 0 24px rgba(120, 210, 255, 0.4);
    animation: rippleExpand 1.2s cubic-bezier(0.16, 0.84, 0.44, 1) forwards;
  }

  .flight-ripple--2 {
    animation-delay: 0.14s;
  }

  .flight-ripple--3 {
    animation-delay: 0.28s;
  }

  @keyframes rippleExpand {
    0%   { opacity: 0.95; transform: scale(0.25); }
    100% { opacity: 0; transform: scale(4.2); }
  }

  /* 进场粒子光点飘散 */
  .intro-particles {
    position: absolute;
    inset: 0;
    overflow: hidden;
  }

  .intro-particle {
    position: absolute;
    bottom: -4%;
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: rgba(150, 225, 255, 0.85);
    box-shadow: 0 0 10px rgba(120, 210, 255, 0.9);
    animation: particleRise 2.6s ease-in infinite;
  }

  .intro-particle.p1 { left: 12%; animation-delay: 0s; }
  .intro-particle.p2 { left: 25%; animation-delay: 0.35s; }
  .intro-particle.p3 { left: 38%; animation-delay: 0.7s; }
  .intro-particle.p4 { left: 50%; animation-delay: 0.15s; }
  .intro-particle.p5 { left: 62%; animation-delay: 0.55s; }
  .intro-particle.p6 { left: 74%; animation-delay: 0.85s; }
  .intro-particle.p7 { left: 85%; animation-delay: 0.25s; }
  .intro-particle.p8 { left: 93%; animation-delay: 0.65s; }

  @keyframes particleRise {
    0%   { transform: translateY(0) scale(1); opacity: 0; }
    12%  { opacity: 0.9; }
    80%  { opacity: 0.4; }
    100% { transform: translateY(-105vh) scale(0.4); opacity: 0; }
  }

  /* 飞行完成锁定准星 */
  .flight-lock-reticle {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 0;
    height: 0;
  }

  .reticle-line {
    position: absolute;
    background: rgba(180, 235, 255, 0.95);
    box-shadow: 0 0 12px rgba(130, 215, 255, 0.9);
  }

  .reticle-t { width: 2px; left: -1px; bottom: 0; animation: reticleV 0.9s cubic-bezier(0.16, 0.84, 0.44, 1) forwards; }
  .reticle-b { width: 2px; left: -1px; top: 0; animation: reticleV 0.9s cubic-bezier(0.16, 0.84, 0.44, 1) forwards; }
  .reticle-l { height: 2px; top: -1px; right: 0; animation: reticleH 0.9s cubic-bezier(0.16, 0.84, 0.44, 1) forwards; }
  .reticle-r { height: 2px; top: -1px; left: 0; animation: reticleH 0.9s cubic-bezier(0.16, 0.84, 0.44, 1) forwards; }

  @keyframes reticleV {
    0%   { height: 0; opacity: 0; }
    25%  { height: 12vmin; opacity: 1; }
    100% { height: 12vmin; opacity: 0; }
  }

  @keyframes reticleH {
    0%   { width: 0; opacity: 0; }
    25%  { width: 12vmin; opacity: 1; }
    100% { width: 12vmin; opacity: 0; }
  }

  /* 全局按钮点击波纹 */
  :deep(.el-button:not(.is-disabled):active) {
    transform: scale(0.96);
    transition: transform 0.08s ease;
  }

  :deep(.el-button:not(.is-disabled)) {
    transition: transform 0.12s ease, box-shadow 0.2s ease;
  }

  :deep(.el-button:not(.is-disabled):hover) {
    transform: translateY(-1px);
  }

  </style>
  
