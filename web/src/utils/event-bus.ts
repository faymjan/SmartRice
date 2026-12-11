import mitt from 'mitt'

export enum EventType {
  AUTH_SHOW_LOGIN = 'auth:show-login',
  /** 全局 Active Farm 切换；各业务页面必须清理旧 Farm 草稿/选择/图层。 */
  ACTIVE_FARM_CHANGED = 'farm:active-changed',
  /** 数字稻田侧栏：取消选中（与地图取消选中一致：去高亮 + 关弹窗） */
  DIGITAL_PADDY_FIELD_MAP_CLEAR = 'digital-paddy:field-map-clear',
  /**
   * 数字稻田侧栏：选中某田块（与地图上点击该田块多边形一致：高亮 + 打开 SoilFieldMapPopup）
   */
  DIGITAL_PADDY_FIELD_MAP_SELECT = 'digital-paddy:field-map-select',
  /**
   * 数字稻田侧栏：控制沙盘田块 GeoJSON 数据源显隐（`soilFiledDataSource.show`）
   */
  DIGITAL_PADDY_SOIL_FIELD_LAYER_VISIBLE = 'digital-paddy:soil-field-layer-visible',
  /** 数字稻田：新增田块 — 开始地图绘制范围（默认 polygon） */
  DIGITAL_PADDY_FIELD_DRAW_START = 'digital-paddy:field-draw-start',
  /** 数字稻田：取消进行中的绘制 */
  DIGITAL_PADDY_FIELD_DRAW_CANCEL = 'digital-paddy:field-draw-cancel',
  /** 数字稻田：清除已绘制预览与表单范围 */
  DIGITAL_PADDY_FIELD_DRAW_CLEAR = 'digital-paddy:field-draw-clear',
  /** 数字稻田：绘制完成（GeoJSON Geometry 字符串） */
  DIGITAL_PADDY_FIELD_DRAW_RESULT = 'digital-paddy:field-draw-result',
  /** 数字稻田：田块数据变更后刷新侧栏列表、地图 GeoJSON、区位统计 */
  DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD = 'digital-paddy:soil-field-list-reload',
  /** 数字稻田：打开侧栏编辑田块面板 */
  DIGITAL_PADDY_FIELD_EDIT = 'digital-paddy:field-edit',
  /** 数字稻田：编辑田块 — 地图顶点编辑开始 */
  DIGITAL_PADDY_FIELD_VERTEX_EDIT_START = 'digital-paddy:field-vertex-edit-start',
  /** 数字稻田：编辑田块 — 地图顶点编辑结束 */
  DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP = 'digital-paddy:field-vertex-edit-stop',
  /** 数字稻田：编辑田块 — 拖动顶点后面范围变更 */
  DIGITAL_PADDY_FIELD_VERTEX_EDIT_CHANGE = 'digital-paddy:field-vertex-edit-change',
  /** 全域稻情：唯一专题选择器控制 WMS 图层 */
  PADDY_CONDITION_LAYER_CHANGE = 'paddy-condition:layer-change',
  /** 种植规划：开始框选田块 */
  PLANTING_PLAN_BOX_SELECT_START = 'planting-plan:box-select-start',
  /** 种植规划：取消框选 */
  PLANTING_PLAN_BOX_SELECT_CANCEL = 'planting-plan:box-select-cancel',
  /** 种植规划：确认框选范围（矩形模式遗留，多边形绘制无需确认） */
  PLANTING_PLAN_BOX_SELECT_CONFIRM = 'planting-plan:box-select-confirm',
  /** 种植规划：选区结果（Polygon GeoJSON 几何字符串） */
  PLANTING_PLAN_BOX_SELECT_RESULT = 'planting-plan:box-select-result',
  /** 种植规划：清除已确认框选范围 */
  PLANTING_PLAN_BOX_SELECT_CLEAR = 'planting-plan:box-select-clear',
  /** 种植规划：高亮已选田块（地图多边形） */
  PLANTING_PLAN_HIGHLIGHT_FIELDS = 'planting-plan:highlight-fields',
  /** 种植规划：回显选区多边形（详情加载 / 非绘制态） */
  PLANTING_PLAN_SHOW_SELECTION_GEOM = 'planting-plan:show-selection-geom',
  /** 处方生成：开始绘制选区 */
  PRESCRIPTION_AOI_BOX_SELECT_START = 'prescription:aoi-box-select-start',
  /** 处方生成：取消绘制选区 */
  PRESCRIPTION_AOI_BOX_SELECT_CANCEL = 'prescription:aoi-box-select-cancel',
  /** 处方生成：确认框选 AOI */
  PRESCRIPTION_AOI_BOX_SELECT_CONFIRM = 'prescription:aoi-box-select-confirm',
  /** 处方生成：框选结果（Polygon GeoJSON 几何字符串） */
  PRESCRIPTION_AOI_BOX_SELECT_RESULT = 'prescription:aoi-box-select-result',
  /** 处方生成：清除已确认选区 */
  PRESCRIPTION_AOI_SELECT_CLEAR = 'prescription:aoi-select-clear',
  /** 处方生成：回显选区多边形（详情加载 / 非绘制态） */
  PRESCRIPTION_SHOW_SELECTION_GEOM = 'prescription:show-selection-geom',
  /** 处方生成：瓦片图层显隐 */
  PRESCRIPTION_MAP_LAYER_VISIBLE = 'prescription:map-layer-visible',
  /** 处方生成：加载瓦片图层 */
  PRESCRIPTION_MAP_LAYER_LOAD = 'prescription:map-layer-load',
  /** 处方生成：移除瓦片图层 */
  PRESCRIPTION_MAP_LAYER_REMOVE = 'prescription:map-layer-remove',
  /** M3M-only presentation controls; no AOI/Field scope mutation. */
  PRESCRIPTION_FIELD_PRESENTATION = 'prescription:field-presentation',
  PRESCRIPTION_BASEMAP_VISIBLE = 'prescription:basemap-visible',
  PRESCRIPTION_RATE_INSPECT = 'prescription:rate-inspect',
  /** 处方生成：加载输入影像 COG 瓦片图层 */
  PRESCRIPTION_INPUT_TILE_LOAD = 'prescription:input-tile-load',
  /** 处方生成：输入影像瓦片显隐 */
  PRESCRIPTION_INPUT_TILE_VISIBLE = 'prescription:input-tile-visible',
  /** 处方生成：输入影像范围框显隐 */
  PRESCRIPTION_INPUT_EXTENT_VISIBLE = 'prescription:input-extent-visible',
  /** 处方生成：移除输入影像图层与范围框 */
  PRESCRIPTION_INPUT_LAYER_REMOVE = 'prescription:input-layer-remove'
}

export type ActiveFarmChangedPayload = {
  previousFarmId: string
  farmId: string
}

export type DigitalPaddyFieldMapSelectPayload = {
  /** 雪花主键，须为 string，勿用 Number() */
  fieldId: string
}

export type DigitalPaddySoilFieldLayerVisiblePayload = {
  visible: boolean
}

export type PaddyConditionLayerChangePayload = {
  layerName: string
  styleName?: string | null
  bbox?: readonly [number, number, number, number]
}

export type DigitalPaddyFieldDrawStartPayload = {
  mode?: 'point' | 'polyline' | 'polygon'
  /** false 时保留已有预览 */
  replace?: boolean
}

export type DigitalPaddyFieldDrawResultPayload = {
  geojson: string
  geometryType: 'Point' | 'LineString' | 'Polygon'
}

export type DigitalPaddyFieldEditPayload = {
  /** 雪花主键，须为 string */
  fieldId: string
}

export type DigitalPaddyFieldVertexEditPayload = {
  geojson: string
}

export type PlantingPlanAreaSelectResultPayload = {
  /** GeoJSON Polygon 几何 JSON 字符串 */
  geojson: string
}

export type PlantingPlanHighlightFieldsPayload = {
  /** 雪花主键列表，须为 string */
  fieldIds: string[]
}

export type PlantingPlanShowSelectionGeomPayload = {
  /** GeoJSON Polygon / Feature；null 表示清除回显 */
  geojson: string | null
}

/** @deprecated 使用 PlantingPlanAreaSelectResultPayload */
export type PlantingPlanBoxSelectResultPayload = PlantingPlanAreaSelectResultPayload

export type PrescriptionAoiBoxSelectResultPayload = {
  /** GeoJSON Polygon 几何 JSON 字符串 */
  geojson: string
}

export type PrescriptionShowSelectionGeomPayload = {
  /** GeoJSON Polygon / Feature；null 表示清除回显 */
  geojson: string | null
}

export type PrescriptionMapLayerVisiblePayload = {
  visible: boolean
  taskId?: string | null
  /** 指定图层语义；缺省时切换全部已加载图层 */
  layerKind?: string | null
}

export type PrescriptionMapLayerLoadPayload = {
  taskId: string
}

export type PrescriptionInputTileLoadPayload = {
  taskId: string
  algorithmMode?: string
  /** COG Range 下载 URL（TIFFImageryProvider 动态切片） */
  tileUrl: string
  /** EPSG:4326 范围 [w,s,e,n] */
  bounds: number[]
  visible?: boolean
}

export type PrescriptionInputVisiblePayload = {
  visible: boolean
}

export type PrescriptionFieldPresentationPayload = {
  boundariesVisible: boolean
  labelsVisible: boolean
}

export type PrescriptionRateInspectPayload = {
  taskId: string
  status: 'rate' | 'nodata' | 'error'
  rawKgHa?: number
}

type EventPayloadMap = {
  [EventType.AUTH_SHOW_LOGIN]: { reason: '401' | 'manual' }
  [EventType.ACTIVE_FARM_CHANGED]: ActiveFarmChangedPayload
  [EventType.DIGITAL_PADDY_FIELD_MAP_CLEAR]: void
  [EventType.DIGITAL_PADDY_FIELD_MAP_SELECT]: DigitalPaddyFieldMapSelectPayload
  [EventType.DIGITAL_PADDY_SOIL_FIELD_LAYER_VISIBLE]: DigitalPaddySoilFieldLayerVisiblePayload
  [EventType.DIGITAL_PADDY_SOIL_FIELD_LIST_RELOAD]: void
  [EventType.DIGITAL_PADDY_FIELD_EDIT]: DigitalPaddyFieldEditPayload
  [EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_START]: DigitalPaddyFieldVertexEditPayload
  [EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_STOP]: void
  [EventType.DIGITAL_PADDY_FIELD_VERTEX_EDIT_CHANGE]: DigitalPaddyFieldVertexEditPayload
  [EventType.DIGITAL_PADDY_FIELD_DRAW_START]: DigitalPaddyFieldDrawStartPayload | undefined
  [EventType.DIGITAL_PADDY_FIELD_DRAW_CANCEL]: void
  [EventType.DIGITAL_PADDY_FIELD_DRAW_CLEAR]: void
  [EventType.DIGITAL_PADDY_FIELD_DRAW_RESULT]: DigitalPaddyFieldDrawResultPayload
  [EventType.PADDY_CONDITION_LAYER_CHANGE]: PaddyConditionLayerChangePayload
  [EventType.PLANTING_PLAN_BOX_SELECT_START]: void
  [EventType.PLANTING_PLAN_BOX_SELECT_CANCEL]: void
  [EventType.PLANTING_PLAN_BOX_SELECT_CONFIRM]: void
  [EventType.PLANTING_PLAN_BOX_SELECT_RESULT]: PlantingPlanAreaSelectResultPayload
  [EventType.PLANTING_PLAN_BOX_SELECT_CLEAR]: void
  [EventType.PLANTING_PLAN_HIGHLIGHT_FIELDS]: PlantingPlanHighlightFieldsPayload
  [EventType.PLANTING_PLAN_SHOW_SELECTION_GEOM]: PlantingPlanShowSelectionGeomPayload
  [EventType.PRESCRIPTION_AOI_BOX_SELECT_START]: void
  [EventType.PRESCRIPTION_AOI_BOX_SELECT_CANCEL]: void
  [EventType.PRESCRIPTION_AOI_BOX_SELECT_CONFIRM]: void
  [EventType.PRESCRIPTION_AOI_BOX_SELECT_RESULT]: PrescriptionAoiBoxSelectResultPayload
  [EventType.PRESCRIPTION_AOI_SELECT_CLEAR]: void
  [EventType.PRESCRIPTION_SHOW_SELECTION_GEOM]: PrescriptionShowSelectionGeomPayload
  [EventType.PRESCRIPTION_MAP_LAYER_VISIBLE]: PrescriptionMapLayerVisiblePayload
  [EventType.PRESCRIPTION_MAP_LAYER_LOAD]: PrescriptionMapLayerLoadPayload
  [EventType.PRESCRIPTION_MAP_LAYER_REMOVE]: void
  [EventType.PRESCRIPTION_FIELD_PRESENTATION]: PrescriptionFieldPresentationPayload
  [EventType.PRESCRIPTION_BASEMAP_VISIBLE]: { visible: boolean }
  [EventType.PRESCRIPTION_RATE_INSPECT]: PrescriptionRateInspectPayload
  [EventType.PRESCRIPTION_INPUT_TILE_LOAD]: PrescriptionInputTileLoadPayload
  [EventType.PRESCRIPTION_INPUT_TILE_VISIBLE]: PrescriptionInputVisiblePayload
  [EventType.PRESCRIPTION_INPUT_EXTENT_VISIBLE]: PrescriptionInputVisiblePayload
  [EventType.PRESCRIPTION_INPUT_LAYER_REMOVE]: void
}

const EventBus = mitt<EventPayloadMap>()

export default EventBus
