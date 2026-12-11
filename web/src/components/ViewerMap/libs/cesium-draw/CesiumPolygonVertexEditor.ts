import {
  CallbackProperty,
  Cartesian2,
  Cartesian3,
  Color,
  CustomDataSource,
  HeightReference,
  PolygonHierarchy,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  type Entity,
  type Viewer
} from 'cesium'
import {
  cartesianPositionsToGeoJsonPolygonText,
  pixelToCartesian
} from './geo-utils'

type CameraControlSnapshot = {
  enableRotate: boolean
  enableTranslate: boolean
  enableTilt: boolean
  enableLook: boolean
  enableZoom: boolean
}

export type PolygonVertexEditChangeCallback = (payload: { geojson: string }) => void

export type PolygonVertexEditOptions = {
  onWarning?: (message: string) => void
}

const MIN_VERTEX_COUNT = 3
const VERTEX_PICK_THRESHOLD_PX = 16
const EDGE_PICK_THRESHOLD_PX = 14

/**
 * 多边形顶点编辑器：拖动 / 边线插点 / 顶点删除。
 */
export class CesiumPolygonVertexEditor {
  private readonly viewer: Viewer
  private readonly layer: CustomDataSource
  private handler: ScreenSpaceEventHandler | null = null
  private positions: Cartesian3[] = []
  private vertexHandles: Entity[] = []
  private draggingIndex: number | null = null
  private pointerMovedWhileDown = false
  private cameraSnapshot: CameraControlSnapshot | null = null
  private onChange: PolygonVertexEditChangeCallback | null = null
  private onWarning: ((message: string) => void) | null = null

  constructor(viewer: Viewer, layerName = 'polygonVertexEditLayer') {
    this.viewer = viewer
    this.layer = new CustomDataSource(layerName)
    void viewer.dataSources.add(this.layer)
  }

  get isActive() {
    return this.positions.length >= 3
  }

  start(
    positions: Cartesian3[],
    onChange: PolygonVertexEditChangeCallback,
    options?: PolygonVertexEditOptions
  ) {
    this.stop()
    if (positions.length < MIN_VERTEX_COUNT) return

    this.positions = positions.map((p) => Cartesian3.clone(p))
    this.onChange = onChange
    this.onWarning = options?.onWarning ?? null
    this.syncGraphics()
    if (this.viewer.dataSources.contains(this.layer)) {
      this.viewer.dataSources.raiseToTop(this.layer)
    }
    this.bindHandler()
    this.viewer.scene.requestRender()
  }

  stop() {
    this.destroyHandler()
    this.restoreCameraControl()
    this.viewer.scene.screenSpaceCameraController.enableInputs = true
    this.layer.entities.removeAll()
    this.positions = []
    this.vertexHandles = []
    this.draggingIndex = null
    this.pointerMovedWhileDown = false
    this.onChange = null
    this.onWarning = null
    this.viewer.scene.requestRender()
  }

  destroy() {
    this.stop()
    void this.viewer.dataSources.remove(this.layer, true)
  }

  private syncGraphics() {
    this.layer.entities.removeAll()
    this.vertexHandles = []
    this.buildGraphics()
  }

  private buildGraphics() {
    const fill = Color.fromCssColorString('#00d5ff').withAlpha(0.22)
    const stroke = Color.fromCssColorString('#e8fbff').withAlpha(0.95)
    const handleColor = Color.fromCssColorString('#00e8ff')
    const handleOutline = Color.fromCssColorString('#b6fbff')

    this.layer.entities.add({
      polygon: {
        hierarchy: new CallbackProperty(() => new PolygonHierarchy(this.positions), false),
        material: fill,
        perPositionHeight: false,
        outline: false,
        heightReference: HeightReference.CLAMP_TO_GROUND
      }
    })

    this.layer.entities.add({
      polyline: {
        positions: new CallbackProperty(() => {
          if (this.positions.length < 2) return this.positions
          return [...this.positions, this.positions[0]]
        }, false),
        width: 3,
        material: stroke,
        clampToGround: true
      }
    })

    this.vertexHandles = this.positions.map((position, index) =>
      this.layer.entities.add({
        id: `field-vertex-handle-${index}`,
        position,
        point: {
          pixelSize: 16,
          color: handleColor,
          outlineColor: handleOutline,
          outlineWidth: 2,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
          heightReference: HeightReference.CLAMP_TO_GROUND
        }
      })
    )
  }

  private resolveVertexIndex(entity: Entity | undefined): number {
    if (!entity) return -1
    const direct = this.vertexHandles.indexOf(entity)
    if (direct >= 0) return direct
    const id = entity.id
    if (typeof id === 'string' && id.startsWith('field-vertex-handle-')) {
      const idx = Number(id.slice('field-vertex-handle-'.length))
      return Number.isFinite(idx) ? idx : -1
    }
    return -1
  }

  /** drillPick 优先；容差拾取兜底（避免被底层田块多边形挡住） */
  private pickVertexIndex(screenPosition: Cartesian2): number {
    const drilled = this.viewer.scene.drillPick(screenPosition)
    for (const picked of drilled) {
      const idx = this.resolveVertexIndex(picked?.id as Entity)
      if (idx >= 0) return idx
    }
    return this.pickVertexIndexByProximity(screenPosition)
  }

  private pickVertexIndexByProximity(screenPosition: Cartesian2, thresholdPx = VERTEX_PICK_THRESHOLD_PX): number {
    const scene = this.viewer.scene
    const scratch = new Cartesian2()
    let bestIndex = -1
    let bestDistance = thresholdPx
    for (let i = 0; i < this.positions.length; i++) {
      const canvasPos = scene.cartesianToCanvasCoordinates(this.positions[i], scratch)
      if (!canvasPos) continue
      const distance = Cartesian2.distance(screenPosition, canvasPos)
      if (distance < bestDistance) {
        bestDistance = distance
        bestIndex = i
      }
    }
    return bestIndex
  }

  private closestPointOnSegment2D(point: Cartesian2, start: Cartesian2, end: Cartesian2): Cartesian2 {
    const ab = Cartesian2.subtract(end, start, new Cartesian2())
    const ap = Cartesian2.subtract(point, start, new Cartesian2())
    const abLen2 = Cartesian2.magnitudeSquared(ab)
    if (abLen2 === 0) return Cartesian2.clone(start, new Cartesian2())
    let t = Cartesian2.dot(ap, ab) / abLen2
    t = Math.max(0, Math.min(1, t))
    return Cartesian2.add(start, Cartesian2.multiplyByScalar(ab, t, new Cartesian2()), new Cartesian2())
  }

  private segmentParameter(point: Cartesian2, start: Cartesian2, end: Cartesian2): number {
    const ab = Cartesian2.subtract(end, start, new Cartesian2())
    const ap = Cartesian2.subtract(point, start, new Cartesian2())
    const abLen2 = Cartesian2.magnitudeSquared(ab)
    if (abLen2 === 0) return 0
    let t = Cartesian2.dot(ap, ab) / abLen2
    return Math.max(0, Math.min(1, t))
  }

  /** 边线容差拾取：返回插入位置（afterIndex + 1）及世界坐标 */
  private pickEdgeInsert(
    screenPosition: Cartesian2,
    thresholdPx = EDGE_PICK_THRESHOLD_PX
  ): { insertIndex: number; cartesian: Cartesian3 } | null {
    const scene = this.viewer.scene
    const scratchA = new Cartesian2()
    const scratchB = new Cartesian2()
    let bestDistance = thresholdPx
    let best: { insertIndex: number; cartesian: Cartesian3 } | null = null

    const count = this.positions.length
    for (let i = 0; i < count; i++) {
      const j = (i + 1) % count
      const start = this.positions[i]
      const end = this.positions[j]
      const startCanvas = scene.cartesianToCanvasCoordinates(start, scratchA)
      const endCanvas = scene.cartesianToCanvasCoordinates(end, scratchB)
      if (!startCanvas || !endCanvas) continue

      const projected = this.closestPointOnSegment2D(screenPosition, startCanvas, endCanvas)
      const distance = Cartesian2.distance(screenPosition, projected)
      if (distance >= bestDistance) continue

      const t = this.segmentParameter(screenPosition, startCanvas, endCanvas)
      bestDistance = distance
      best = {
        insertIndex: i + 1,
        cartesian: Cartesian3.lerp(start, end, t, new Cartesian3())
      }
    }

    return best
  }

  private insertVertex(insertIndex: number, cartesian: Cartesian3) {
    this.positions.splice(insertIndex, 0, Cartesian3.clone(cartesian))
    this.syncGraphics()
    this.viewer.scene.requestRender()
  }

  private removeVertex(index: number): boolean {
    if (this.positions.length <= MIN_VERTEX_COUNT) {
      this.onWarning?.('多边形至少需要 3 个顶点')
      return false
    }
    this.positions.splice(index, 1)
    this.syncGraphics()
    this.viewer.scene.requestRender()
    return true
  }

  private updateHoverCursor(screenPosition: Cartesian2) {
    if (this.draggingIndex != null) return
    if (this.pickVertexIndex(screenPosition) >= 0) {
      this.viewer.canvas.style.cursor = 'grab'
      return
    }
    if (this.pickEdgeInsert(screenPosition)) {
      this.viewer.canvas.style.cursor = 'crosshair'
      return
    }
    this.viewer.canvas.style.cursor = ''
  }

  private bindHandler() {
    this.handler = new ScreenSpaceEventHandler(this.viewer.scene.canvas)

    this.handler.setInputAction((movement: { position: Cartesian2 }) => {
      const index = this.pickVertexIndex(movement.position)
      if (index < 0) return

      this.draggingIndex = index
      this.pointerMovedWhileDown = false
      this.disableCameraControl()
      this.viewer.canvas.style.cursor = 'grabbing'
      this.viewer.scene.screenSpaceCameraController.enableInputs = false
    }, ScreenSpaceEventType.LEFT_DOWN)

    this.handler.setInputAction((movement: { endPosition: Cartesian2 }) => {
      if (this.draggingIndex == null) {
        this.updateHoverCursor(movement.endPosition)
        return
      }
      this.pointerMovedWhileDown = true
      const cartesian = pixelToCartesian(this.viewer, movement.endPosition)
      if (!cartesian) return

      this.positions[this.draggingIndex] = cartesian
      const handle = this.vertexHandles[this.draggingIndex]
      if (handle) {
        handle.position = cartesian as any
      }
      this.viewer.scene.requestRender()
    }, ScreenSpaceEventType.MOUSE_MOVE)

    this.handler.setInputAction(() => {
      if (this.draggingIndex == null) return

      this.draggingIndex = null
      this.restoreCameraControl()
      this.viewer.scene.screenSpaceCameraController.enableInputs = true
      this.viewer.canvas.style.cursor = ''
      this.emitChange()
      this.viewer.scene.requestRender()
    }, ScreenSpaceEventType.LEFT_UP)

    this.handler.setInputAction((movement: { position: Cartesian2 }) => {
      if (this.pointerMovedWhileDown) {
        this.pointerMovedWhileDown = false
        return
      }
      if (this.pickVertexIndex(movement.position) >= 0) return

      const edge = this.pickEdgeInsert(movement.position)
      if (!edge) return

      this.insertVertex(edge.insertIndex, edge.cartesian)
      this.emitChange()
    }, ScreenSpaceEventType.LEFT_CLICK)

    this.handler.setInputAction((movement: { position: Cartesian2 }) => {
      const index = this.pickVertexIndex(movement.position)
      if (index < 0) return
      if (this.removeVertex(index)) {
        this.emitChange()
      }
    }, ScreenSpaceEventType.RIGHT_CLICK)
  }

  private emitChange() {
    if (!this.onChange || this.positions.length < MIN_VERTEX_COUNT) return
    this.onChange({
      geojson: cartesianPositionsToGeoJsonPolygonText(this.positions, true)
    })
  }

  private disableCameraControl() {
    if (this.cameraSnapshot) return
    const ctrl = this.viewer.scene.screenSpaceCameraController
    this.cameraSnapshot = {
      enableRotate: ctrl.enableRotate,
      enableTranslate: ctrl.enableTranslate,
      enableTilt: ctrl.enableTilt,
      enableLook: ctrl.enableLook,
      enableZoom: ctrl.enableZoom
    }
    ctrl.enableRotate = false
    ctrl.enableTranslate = false
    ctrl.enableTilt = false
    ctrl.enableLook = false
  }

  private restoreCameraControl() {
    if (!this.cameraSnapshot) return
    const ctrl = this.viewer.scene.screenSpaceCameraController
    ctrl.enableRotate = this.cameraSnapshot.enableRotate
    ctrl.enableTranslate = this.cameraSnapshot.enableTranslate
    ctrl.enableTilt = this.cameraSnapshot.enableTilt
    ctrl.enableLook = this.cameraSnapshot.enableLook
    ctrl.enableZoom = this.cameraSnapshot.enableZoom
    this.cameraSnapshot = null
  }

  private destroyHandler() {
    if (this.handler) {
      this.handler.destroy()
      this.handler = null
    }
    this.viewer.canvas.style.cursor = ''
  }
}
