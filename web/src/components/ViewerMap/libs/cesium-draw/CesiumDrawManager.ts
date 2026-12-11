import {
  CallbackProperty,
  Cartesian2,
  Color,
  CustomDataSource,
  HeightReference,
  PolygonHierarchy,
  Rectangle,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  type Cartesian3,
  type Entity,
  type Viewer
} from 'cesium'
import {
  bboxToWgs84CornerPositions,
  buildGeoJsonGeometry,
  buildPolygonGeoJsonFromBbox,
  cartesianArrayToWgs84,
  cartesianToWgs84,
  isValidWgs84Bbox,
  pixelToCartesian,
  wgs84BboxFromTwoPoints
} from './geo-utils'
import {
  DrawGraphicType,
  type ActiveDrawSession,
  type CesiumDrawManagerOptions,
  type DrawCompleteCallback,
  type DrawCompletePayload,
  type DrawMode,
  type DrawStyleOptions,
  type Wgs84Bbox
} from './types'

const DEFAULT_STYLE: DrawStyleOptions = {
  point: {
    pixelSize: 8,
    color: Color.fromCssColorString('#7cc5eb'),
    outlineColor: Color.WHITE,
    outlineWidth: 2
  },
  polyline: {
    width: 3,
    material: Color.fromCssColorString('#ffe8b8'),
    clampToGround: true
  },
  polygon: {
    material: Color.fromCssColorString('#7cc5eb').withAlpha(0.25),
    outline: true,
    outlineColor: Color.fromCssColorString('#7cc5eb').withAlpha(0.95),
    outlineWidth: 2,
    perPositionHeight: false
  },
  rectangle: {
    material: Color.fromCssColorString('#ffb347').withAlpha(0.2),
    outline: true,
    outlineColor: Color.fromCssColorString('#ffe8b8').withAlpha(0.95),
    outlineWidth: 2
  }
}

/**
 * Cesium 交互标绘管理器（参考 gitee.com/cyd1310997/cesium-draw 的 GraphicManager）
 * 支持 point / polyline / polygon：左键加点，右键结束。
 */
export class CesiumDrawManager {
  private readonly viewer: Viewer
  private readonly drawLayer: CustomDataSource
  private readonly style: DrawStyleOptions
  private readonly clampToGround: boolean

  private handler: ScreenSpaceEventHandler | null = null
  private session: ActiveDrawSession | null = null
  private onComplete: DrawCompleteCallback | null = null
  private onAbort: ((message: string) => void) | null = null
  private tipEl: HTMLDivElement | null = null

  constructor(viewer: Viewer, options: CesiumDrawManagerOptions = {}) {
    this.viewer = viewer
    this.clampToGround = options.clampToGround ?? true
    this.style = {
      point: { ...DEFAULT_STYLE.point, ...options.style?.point },
      polyline: { ...DEFAULT_STYLE.polyline, ...options.style?.polyline },
      polygon: { ...DEFAULT_STYLE.polygon, ...options.style?.polygon },
      rectangle: { ...DEFAULT_STYLE.rectangle, ...options.style?.rectangle }
    }
    this.drawLayer = new CustomDataSource(options.layerName ?? 'cesiumDrawLayer')
    void this.viewer.dataSources.add(this.drawLayer)
  }

  get dataSource() {
    return this.drawLayer
  }

  get isDrawing() {
    return this.session !== null
  }

  startDraw(
    type: DrawMode,
    onComplete: DrawCompleteCallback,
    onAbort?: (message: string) => void
  ): void {
    this.cancelDraw()
    this.onComplete = onComplete
    this.onAbort = onAbort ?? null
    this.session = {
      type: type as DrawGraphicType,
      positions: [],
      entity: null,
      outlineEntity: null,
      vertexEntities: [],
      liveBbox: { west: 0, south: 0, east: 0, north: 0 },
      lastPreviewCartesian: null
    }
    this.showTip(this.tipText(type as DrawGraphicType))
    this.viewer.canvas.style.cursor = 'crosshair'
    if (type === DrawGraphicType.RECTANGLE) {
      this.bindRectangleHandler(false)
      return
    }
    this.bindHandler(type as DrawGraphicType)
  }

  /**
   * 矩形框选会话：两次左键定对角点，可重复绘制；需外部调用 cancelDraw 结束。
   */
  startRectangleSelect(onUpdate: DrawCompleteCallback, onAbort?: (message: string) => void): void {
    this.cancelDraw()
    this.onComplete = onUpdate
    this.onAbort = onAbort ?? null
    this.session = {
      type: DrawGraphicType.RECTANGLE,
      positions: [],
      entity: null,
      outlineEntity: null,
      vertexEntities: [],
      liveBbox: { west: 0, south: 0, east: 0, north: 0 },
      lastPreviewCartesian: null
    }
    this.showTip(this.tipText(DrawGraphicType.RECTANGLE))
    this.viewer.canvas.style.cursor = 'crosshair'
    this.bindRectangleHandler(true)
  }

  cancelDraw(): void {
    this.destroyHandler()
    this.removeTip()
    this.viewer.canvas.style.cursor = ''
    if (this.session) {
      this.removeSessionGraphics(this.session)
      this.session = null
    }
    this.onComplete = null
    this.onAbort = null
    this.viewer.scene.requestRender()
  }

  clearAll(): void {
    this.cancelDraw()
    this.drawLayer.entities.removeAll()
    this.viewer.scene.requestRender()
  }

  removeEntity(entity: Entity | null | undefined): void {
    if (!entity) return
    if (this.drawLayer.entities.contains(entity)) {
      this.drawLayer.entities.remove(entity)
    }
  }

  destroy(): void {
    this.cancelDraw()
    if (this.tipEl?.parentNode) {
      this.tipEl.parentNode.removeChild(this.tipEl)
    }
    this.tipEl = null
    void this.viewer.dataSources.remove(this.drawLayer, true)
  }

  private tipText(type: DrawGraphicType): string {
    if (type === DrawGraphicType.POINT) return '左键放置点，右键确认'
    if (type === DrawGraphicType.POLYLINE) return '左键标绘顶点，右键结束'
    if (type === DrawGraphicType.RECTANGLE) return '左键选择第一个角点，移动预览，再次左键选择对角点'
    return '左键标绘多边形顶点，右键结束（至少 3 个点）'
  }

  private showTip(text: string) {
    if (!this.tipEl) {
      const el = document.createElement('div')
      el.className = 'cesium-draw-cursor-tip'
      Object.assign(el.style, {
        position: 'fixed',
        zIndex: '99999',
        pointerEvents: 'none',
        padding: '4px 10px',
        borderRadius: '4px',
        fontSize: '12px',
        color: '#eaf7ff',
        background: 'rgba(10, 28, 42, 0.88)',
        border: '1px solid rgba(124, 197, 235, 0.6)',
        boxShadow: '0 0 10px rgba(104, 183, 224, 0.25)',
        transform: 'translate(12px, 12px)',
        display: 'none'
      })
      document.body.appendChild(el)
      this.tipEl = el
    }
    this.tipEl.textContent = text
    this.tipEl.style.display = 'block'
  }

  private moveTip(px: Cartesian2) {
    if (!this.tipEl) return
    this.tipEl.style.left = `${px.x}px`
    this.tipEl.style.top = `${px.y}px`
  }

  private removeTip() {
    if (this.tipEl) {
      this.tipEl.style.display = 'none'
    }
  }

  private bindHandler(type: DrawGraphicType) {
    this.handler = new ScreenSpaceEventHandler(this.viewer.scene.canvas)

    this.handler.setInputAction((movement: { position: Cartesian2 }) => {
      const cartesian = pixelToCartesian(this.viewer, movement.position)
      if (!cartesian || !this.session) return

      if (type === DrawGraphicType.POINT) {
        this.session.positions = [cartesian]
        this.ensurePointEntity(this.session)
        this.viewer.scene.requestRender()
        return
      }

      if (this.session.positions.length === 0) {
        this.session.positions.push(cartesian)
        this.addVertexMarker(this.session, cartesian)
        this.ensureShapeEntity(this.session, type)
      } else {
        this.session.positions.push(cartesian)
        this.addVertexMarker(this.session, cartesian)
      }
      this.viewer.scene.requestRender()
    }, ScreenSpaceEventType.LEFT_CLICK)

    this.handler.setInputAction((movement: { endPosition: Cartesian2 }) => {
      this.moveTip(movement.endPosition)
      if (!this.session || this.session.positions.length === 0) return
      if (this.session.type === DrawGraphicType.POINT) return

      const cartesian = pixelToCartesian(this.viewer, movement.endPosition)
      if (!cartesian) return

      const preview = [...this.session.positions, cartesian]
      this.updateShapePreview(this.session, preview)
      this.viewer.scene.requestRender()
    }, ScreenSpaceEventType.MOUSE_MOVE)

    this.handler.setInputAction(() => {
      this.finishDraw(type)
    }, ScreenSpaceEventType.RIGHT_CLICK)
  }

  private bindRectangleHandler(repeatable: boolean) {
    this.handler = new ScreenSpaceEventHandler(this.viewer.scene.canvas)

    this.handler.setInputAction((movement: { position: Cartesian2 }) => {
      const session = this.session
      if (!session?.liveBbox) return

      const cartesian = this.pickStableCartesian(movement.position, session)
      if (!cartesian) return

      if (session.positions.length === 0) {
        session.positions = [cartesian]
        session.lastPreviewCartesian = cartesian
        this.addVertexMarker(session, cartesian)
        if (session.entity) {
          this.drawLayer.entities.remove(session.entity)
          session.entity = null
        }
        return
      }

      if (session.positions.length === 1) {
        session.positions.push(cartesian)
        this.addVertexMarker(session, cartesian)
        this.updateRectangleFromCartesians(session.positions[0], cartesian)

        const finished = this.finishRectangleDraw(repeatable)
        if (!finished) {
          session.positions.pop()
          const lastVertex = session.vertexEntities.pop()
          if (lastVertex) this.drawLayer.entities.remove(lastVertex)
          return
        }

        if (repeatable) {
          session.positions = []
          session.lastPreviewCartesian = null
          session.vertexEntities.forEach((entity) => this.drawLayer.entities.remove(entity))
          session.vertexEntities = []
        }
      }
    }, ScreenSpaceEventType.LEFT_CLICK)

    this.handler.setInputAction((movement: { endPosition: Cartesian2 }) => {
      this.moveTip(movement.endPosition)
      const session = this.session
      if (!session || session.positions.length !== 1) return

      const cartesian = this.pickStableCartesian(movement.endPosition, session)
      if (!cartesian) return

      this.updateRectangleFromCartesians(session.positions[0], cartesian)
    }, ScreenSpaceEventType.MOUSE_MOVE)
  }

  /** 预览拾取：优先椭球面，失败时沿用上一帧有效点，减少地形 pick 抖动 */
  private pickStableCartesian(pixel: Cartesian2, session: ActiveDrawSession): Cartesian3 | null {
    const ellipsoidHit =
      this.viewer.camera.pickEllipsoid(pixel, this.viewer.scene.globe.ellipsoid) ?? null
    if (ellipsoidHit) {
      session.lastPreviewCartesian = ellipsoidHit
      return ellipsoidHit
    }

    const terrainHit = pixelToCartesian(this.viewer, pixel)
    if (terrainHit) {
      session.lastPreviewCartesian = terrainHit
      return terrainHit
    }

    return session.lastPreviewCartesian ?? null
  }

  private updateRectangleFromCartesians(start: Cartesian3, end: Cartesian3) {
    const session = this.session
    if (!session?.liveBbox) return

    const bbox = wgs84BboxFromTwoPoints(cartesianToWgs84(start), cartesianToWgs84(end))
    Object.assign(session.liveBbox, bbox)

    if (!isValidWgs84Bbox(session.liveBbox)) {
      return
    }

    this.ensureRectanglePreviewEntity(session)
  }

  /** 预览阶段：仅 CallbackProperty + 椭球面高度，避免贴地重建导致闪烁 */
  private ensureRectanglePreviewEntity(session: ActiveDrawSession) {
    const bbox = session.liveBbox
    if (!bbox || !isValidWgs84Bbox(bbox)) return

    const s = this.style.rectangle!
    if (!session.entity) {
      session.entity = this.drawLayer.entities.add({
        rectangle: {
          coordinates: new CallbackProperty(() => {
            const live = session.liveBbox
            if (!live || !isValidWgs84Bbox(live)) {
              return Rectangle.fromDegrees(0, 0, 0, 0)
            }
            return Rectangle.fromDegrees(live.west, live.south, live.east, live.north)
          }, false),
          material: s.material,
          outline: s.outline ?? true,
          outlineColor: s.outlineColor,
          outlineWidth: s.outlineWidth,
          height: 0,
          heightReference: HeightReference.NONE
        }
      })
    }
  }

  /** 绘制完成：固化为静态坐标，按需贴地 */
  private finalizeRectangleEntity(session: ActiveDrawSession) {
    if (!session.entity?.rectangle || !session.liveBbox) return

    const bbox = session.liveBbox
    session.entity.rectangle.coordinates = Rectangle.fromDegrees(
      bbox.west,
      bbox.south,
      bbox.east,
      bbox.north
    ) as any
    session.entity.rectangle.heightReference = (this.clampToGround
      ? HeightReference.CLAMP_TO_GROUND
      : HeightReference.NONE) as any
  }

  private buildRectanglePayload(session: ActiveDrawSession): DrawCompletePayload | null {
    const bbox = session.liveBbox
    if (!isValidWgs84Bbox(bbox)) return null

    const safeBbox = bbox as Wgs84Bbox
    const positions = bboxToWgs84CornerPositions(safeBbox)
    const geometry = buildPolygonGeoJsonFromBbox(safeBbox)
    return {
      type: DrawGraphicType.RECTANGLE,
      geometry,
      geojson: JSON.stringify(geometry),
      positions,
      entity: session.entity ?? undefined
    }
  }

  private finishRectangleDraw(repeatable: boolean): boolean {
    const session = this.session
    if (!session || !this.onComplete) return false

    const payload = this.buildRectanglePayload(session)
    if (!payload) {
      this.onAbort?.('两点距离过近，请重新选择对角点')
      if (!repeatable) {
        this.cancelDraw()
      }
      return false
    }

    this.finalizeRectangleEntity(session)

    const callback = this.onComplete
    if (repeatable) {
      callback(payload)
      return true
    }

    this.session = null
    this.onComplete = null
    this.destroyHandler()
    this.removeTip()
    this.viewer.canvas.style.cursor = ''
    callback(payload)
    this.viewer.scene.requestRender()
    return true
  }

  private finishDraw(type: DrawGraphicType) {
    if (!this.session || !this.onComplete) {
      this.cancelDraw()
      return
    }

    const positions = [...this.session.positions]
    const minPoints =
      type === DrawGraphicType.POINT ? 1 : type === DrawGraphicType.POLYLINE ? 2 : 3

    if (positions.length < minPoints) {
      const msg =
        type === DrawGraphicType.POINT
          ? '请先左键放置点'
          : type === DrawGraphicType.POLYLINE
            ? '折线至少需要 2 个顶点'
            : '多边形至少需要 3 个顶点'
      this.onAbort?.(msg)
      this.cancelDraw()
      return
    }

    const wgs84 = cartesianArrayToWgs84(positions)
    const geoType =
      type === DrawGraphicType.POINT ? 'Point' : type === DrawGraphicType.POLYLINE ? 'LineString' : 'Polygon'
    const geometry = buildGeoJsonGeometry(geoType, wgs84)
    const payload: DrawCompletePayload = {
      type,
      geometry,
      geojson: JSON.stringify(geometry),
      positions: wgs84,
      entity: this.session.entity ?? undefined
    }

    this.finalizeEntity(this.session, type)
    const callback = this.onComplete
    this.session = null
    this.onComplete = null
    this.destroyHandler()
    this.removeTip()
    this.viewer.canvas.style.cursor = ''
    callback(payload)
    this.viewer.scene.requestRender()
  }

  private ensurePointEntity(session: ActiveDrawSession) {
    if (session.entity) {
      session.entity.position = session.positions[0] as any
      return
    }
    const s = this.style.point!
    session.entity = this.drawLayer.entities.add({
      position: session.positions[0],
      point: {
        pixelSize: s.pixelSize,
        color: s.color,
        outlineColor: s.outlineColor,
        outlineWidth: s.outlineWidth,
        heightReference: this.clampToGround ? HeightReference.CLAMP_TO_GROUND : HeightReference.NONE
      }
    })
  }

  private ensureShapeEntity(session: ActiveDrawSession, type: DrawGraphicType) {
    if (session.entity) return

    if (type === DrawGraphicType.POLYLINE) {
      const s = this.style.polyline!
      session.entity = this.drawLayer.entities.add({
        polyline: {
          positions: new CallbackProperty(() => session.positions, false),
          width: s.width,
          material: s.material,
          clampToGround: s.clampToGround ?? this.clampToGround
        }
      })
      return
    }

    const s = this.style.polygon!
    session.entity = this.drawLayer.entities.add({
      polygon: {
        hierarchy: new CallbackProperty(
          () => new PolygonHierarchy(session.positions),
          false
        ),
        material: s.material,
        perPositionHeight: s.perPositionHeight ?? !this.clampToGround,
        outline: false
      }
    })

    if (s.outline) {
      session.outlineEntity = this.drawLayer.entities.add({
        polyline: {
          positions: new CallbackProperty(() => {
            if (session.positions.length < 2) return session.positions
            return [...session.positions, session.positions[0]]
          }, false),
          width: s.outlineWidth,
          material: s.outlineColor,
          clampToGround: this.clampToGround
        }
      })
    }
  }

  private updateShapePreview(session: ActiveDrawSession, preview: Cartesian3[]) {
    if (session.type === DrawGraphicType.POLYLINE) {
      if (session.entity?.polyline) {
        ;(session.entity.polyline.positions as any) = new CallbackProperty(() => preview, false)
      }
      return
    }
    if (session.type === DrawGraphicType.POLYGON) {
      if (session.entity?.polygon) {
        ;(session.entity.polygon.hierarchy as any) = new CallbackProperty(
          () => new PolygonHierarchy(preview),
          false
        )
      }
      if (session.outlineEntity?.polyline) {
        ;(session.outlineEntity.polyline.positions as any) = new CallbackProperty(() => {
          if (preview.length < 2) return preview
          return [...preview, preview[0]]
        }, false)
      }
    }
  }

  private addVertexMarker(session: ActiveDrawSession, cartesian: Cartesian3) {
    const s = this.style.point!
    const marker = this.drawLayer.entities.add({
      position: cartesian,
      point: {
        pixelSize: (s.pixelSize ?? 8) - 2,
        color: s.color,
        outlineColor: s.outlineColor,
        outlineWidth: 1,
        heightReference: this.clampToGround ? HeightReference.CLAMP_TO_GROUND : HeightReference.NONE
      }
    })
    session.vertexEntities.push(marker)
  }

  private finalizeEntity(session: ActiveDrawSession, type: DrawGraphicType) {
    const fixed = [...session.positions]
    if (type === DrawGraphicType.POINT && session.entity) {
      session.entity.position = fixed[0] as any
      return
    }
    if (type === DrawGraphicType.POLYLINE && session.entity?.polyline) {
      session.entity.polyline.positions = fixed as any
      return
    }
    if (type === DrawGraphicType.POLYGON && session.entity?.polygon) {
      session.entity.polygon.hierarchy = new PolygonHierarchy(fixed) as any
      if (session.outlineEntity?.polyline) {
        session.outlineEntity.polyline.positions = [...fixed, fixed[0]] as any
      }
    }
    session.vertexEntities.forEach((e) => this.drawLayer.entities.remove(e))
    session.vertexEntities = []
  }

  private removeSessionGraphics(session: ActiveDrawSession) {
    session.vertexEntities.forEach((e) => this.drawLayer.entities.remove(e))
    if (session.outlineEntity) this.drawLayer.entities.remove(session.outlineEntity)
    if (session.entity) this.drawLayer.entities.remove(session.entity)
  }

  private destroyHandler() {
    if (this.handler) {
      this.handler.destroy()
      this.handler = null
    }
  }
}
