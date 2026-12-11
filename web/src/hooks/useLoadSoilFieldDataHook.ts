import { ref } from 'vue'
import {
  Cartesian2,
  Cartesian3,
  Cartographic,
  Color,
  ConstantProperty,
  DistanceDisplayCondition,
  GeoJsonDataSource,
  HorizontalOrigin,
  JulianDate,
  LabelStyle,
  NearFarScalar,
  PropertyBag,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  VerticalOrigin,
  Viewer
} from 'cesium'
import * as Cesium from 'cesium'
import to from 'await-to-js'
import { getScreenFieldList } from '@/api/business/screen'
import { appLogger } from '@/utils/logger'
import { isSameFieldId, normalizeFieldId } from '@/utils/field-id'
import { fieldDisplayNumber } from '@/utils/field-display'
import { isFieldMapInteractionEnabled } from '@/hooks/useMapInteractionMode'
import { convertGeojsonCoordsWgs84ToGcj02 } from '@/utils/gcj02'

type FieldStyle = { fill: Color; stroke: Color; strokeWidth: number }

export type SoilFieldPickResult = {
  id: number | string | null
  name: string
  entity: any
}

export type SoilFieldBounds = [west: number, south: number, east: number, north: number]

export type SoilFieldLoadResult = {
  locatableFieldCount: number
  bounds: SoilFieldBounds | null
}

type LoadSoilFieldDataHookOptions = {
  /**
   * 是否允许点击高亮
   * 默认 true
   */
  enableClick?: boolean
  /**
   * 是否允许右键菜单
   * 默认 true
   */
  enableContextMenu?: boolean
  /**
   * 点击地块后的回调
   */
  onEntityClick?: (payload: SoilFieldPickResult) => void
  /**
   * 右键点击地块后的回调（屏幕坐标为 Cesium canvas 像素）
   */
  onEntityContextMenu?: (payload: SoilFieldPickResult & { screenPosition: { x: number; y: number } }) => void
  /**
   * 取消选中（点击空白/再次点击同一地块）回调
   */
  onEntityUnselect?: () => void
}

const cropTypeStyleMap: Record<string, FieldStyle> = {
  '1': {
    // 1 = 水稻：高对比青蓝，避免与绿色遥感底图“融色”
    fill: Color.fromCssColorString('#00D5FF').withAlpha(0.24),
    stroke: Color.fromCssColorString('#E8FBFF').withAlpha(0.98),
    strokeWidth: 3.4
  },
  '2': {
    fill: Color.fromCssColorString('#FFB347').withAlpha(0.22),
    stroke: Color.fromCssColorString('#FFE7B8').withAlpha(0.96),
    strokeWidth: 3.0
  },
  '3': {
    fill: Color.fromCssColorString('#A78BFA').withAlpha(0.22),
    stroke: Color.fromCssColorString('#E6DCFF').withAlpha(0.96),
    strokeWidth: 3.0
  }
}

const defaultFieldStyle: FieldStyle = {
  fill: Color.fromCssColorString('#5FA8FF').withAlpha(0.2),
  stroke: Color.fromCssColorString('#D7E9FF').withAlpha(0.95),
  strokeWidth: 2.8
}

/** 名称标牌相对地心锚点向上的高度（米），与折线长度一致 */
const FIELD_CALLOUT_LINE_HEIGHT_METERS = 46

/** 名称折线 + 标签仅在相机距其 0～此距离（米）内显示 */
const FIELD_CALLOUT_MAX_DISPLAY_DISTANCE_METERS = 3000

const extendBoundsFromCoordinates = (value: unknown, bounds: SoilFieldBounds) => {
  if (!Array.isArray(value)) return
  if (
    value.length >= 2 &&
    typeof value[0] === 'number' &&
    typeof value[1] === 'number'
  ) {
    const longitude = value[0]
    const latitude = value[1]
    if (
      Number.isFinite(longitude) && Number.isFinite(latitude) &&
      longitude >= -180 && longitude <= 180 && latitude >= -90 && latitude <= 90
    ) {
      bounds[0] = Math.min(bounds[0], longitude)
      bounds[1] = Math.min(bounds[1], latitude)
      bounds[2] = Math.max(bounds[2], longitude)
      bounds[3] = Math.max(bounds[3], latitude)
    }
    return
  }
  value.forEach((child) => extendBoundsFromCoordinates(child, bounds))
}

const finalizeBounds = (bounds: SoilFieldBounds): SoilFieldBounds | null => {
  if (!bounds.every(Number.isFinite) || bounds[0] >= bounds[2] || bounds[1] >= bounds[3]) return null
  return bounds
}

const averageCartographicFromPositions = (positions: Cesium.Cartesian3[]) => {
  if (!positions?.length) return null
  let sumLon = 0
  let sumLat = 0
  let sumH = 0
  const n = positions.length
  for (let i = 0; i < n; i++) {
    const c = Cartographic.fromCartesian(positions[i])
    sumLon += c.longitude
    sumLat += c.latitude
    sumH += c.height
  }
  return {
    longitude: sumLon / n,
    latitude: sumLat / n,
    height: sumH / n
  }
}

export const useLoadSoilFieldDataHook = (options: LoadSoilFieldDataHookOptions = {}) => {
  const {
    enableClick = true,
    enableContextMenu = true,
    onEntityClick,
    onEntityContextMenu,
    onEntityUnselect
  } = options
  const loading = ref(false)
  const soilFiledDataSource = new GeoJsonDataSource('soilFiledDataSource')
  let selectedEntity: any = null
  const planHighlightEntities: any[] = []
  let clickHandler: ScreenSpaceEventHandler | null = null
  let canvasContextMenuPrevent: ((e: Event) => void) | null = null
  let boundCanvas: HTMLCanvasElement | null = null
  let boundViewer: Viewer | null = null
  let prescriptionPresentation = false
  let prescriptionBoundariesVisible = true
  let prescriptionLabelsVisible = false

  const loadSoilFieldData = async (): Promise<SoilFieldLoadResult> => {
    loading.value = true
    try {
      soilFiledDataSource.entities.removeAll()
      const [err, res] = await to(getScreenFieldList())
      if (err || !res || res.code !== 200) {
        appLogger.error('loadSoilFieldData::', err)
        return { locatableFieldCount: 0, bounds: null }
      }

      const dataList = Array.isArray(res.data) ? res.data : []
      const featureList: any[] = []
      const fieldBounds: SoilFieldBounds = [Infinity, Infinity, -Infinity, -Infinity]
      for (let i = 0, len = dataList.length; i < len; i++) {
        const item = dataList[i]
        if (!item?.geom) continue
        let geoJsonGeometry: any = null
        try {
          geoJsonGeometry = typeof item.geom === 'string' ? JSON.parse(item.geom) : item.geom
        } catch (parseErr) {
          appLogger.warn('地块GeoJSON解析失败，已跳过：', parseErr, item)
          continue
        }
        if (!['Polygon', 'MultiPolygon'].includes(String(geoJsonGeometry?.type || ''))) continue

        // WGS84 → GCJ-02：高德底图基于火星坐标，田块几何需同步偏移以对齐底图
        geoJsonGeometry.coordinates = convertGeojsonCoordsWgs84ToGcj02(geoJsonGeometry.coordinates)

        extendBoundsFromCoordinates(geoJsonGeometry.coordinates, fieldBounds)

        featureList.push({
          type: 'Feature',
          geometry: geoJsonGeometry,
          properties: {
            id: normalizeFieldId(item.id) ?? String(item.id ?? ''),
            name: item.name,
            displayNumber: fieldDisplayNumber(item),
            cropType: item.cropType,
            area: item.area
          }
        })
      }

      if (!featureList.length) return { locatableFieldCount: 0, bounds: null }

      await soilFiledDataSource.process(
        {
          type: 'FeatureCollection',
          features: featureList
        } as any,
        {
          stroke: defaultFieldStyle.stroke,
          fill: defaultFieldStyle.fill,
          strokeWidth: defaultFieldStyle.strokeWidth,
          clampToGround: true
        }
      )

      soilFiledDataSource.entities.values.forEach((entity) => applyEntityStyle(entity))

      const polygonEntities = soilFiledDataSource.entities.values.filter((e) => e.polygon)
      // MultiPolygon parts share a business field id. Add one label per field,
      // anchored to its largest part, rather than duplicating Cesium entity ids.
      const labelledFields = new Set<string>()
      polygonEntities.forEach((entity) => {
        const id = normalizeFieldId(entity.properties?.id?.getValue(JulianDate.now()))
        if (!id || labelledFields.has(id)) return
        labelledFields.add(id)
        attachFieldNameCallout(findEntityByFieldId(id))
      })
      if (prescriptionPresentation) applyPrescriptionPresentation()
      return {
        locatableFieldCount: featureList.length,
        bounds: finalizeBounds(fieldBounds)
      }
    } finally {
      loading.value = false
    }
  }

  const getStyleByEntity = (entity: any): FieldStyle => {
    const now = JulianDate.now()
    const cropTypeValue = entity.properties?.cropType?.getValue(now)
    const cropType = String(cropTypeValue ?? '')
    return cropTypeStyleMap[cropType] || defaultFieldStyle
  }

  const applyEntityStyle = (entity: any, highlight = false) => {
    if (!entity?.polygon) return
    if (prescriptionPresentation) {
      const positions = entity.polygon.hierarchy?.getValue?.(JulianDate.now())?.positions || []
      entity.polygon.material = Color.TRANSPARENT as any
      entity.polygon.outline = false as any
      entity.polyline = {
        positions: positions.length ? [...positions, positions[0]] : [],
        clampToGround: true,
        width: 1.7,
        material: Color.fromCssColorString('#cde4f3').withAlpha(0.82),
        show: prescriptionBoundariesVisible
      } as any
      return
    }
    if (highlight) {
      entity.polygon.material = Color.fromCssColorString('#FFFFFF').withAlpha(0.12) as any
      entity.polygon.outline = false as any
      applyGlowBoundary(entity, true)
      return
    }
    const style = getStyleByEntity(entity)
    entity.polygon.material = style.fill as any
    entity.polygon.outline = false as any
    applyGlowBoundary(entity, false, style)
  }

  /**
   * 为单个田块多边形实体添加：地面锚点 + 垂直连线 + 带背景名称标签（与沙盘科技风一致）。
   */
  const attachFieldNameCallout = (polygonEntity: any) => {
    if (!polygonEntity?.polygon) return
    const now = JulianDate.now()
    const hierarchy = polygonEntity.polygon?.hierarchy?.getValue?.(now)
    const positions = hierarchy?.positions
    if (!positions?.length) return

    const avg = averageCartographicFromPositions(positions)
    if (!avg) return

    const fieldId = polygonEntity.properties?.id?.getValue?.(now)
    const nameText = `田块 ${polygonEntity.properties?.displayNumber?.getValue?.(now) || '--'}`

    const bottom = Cartesian3.fromRadians(avg.longitude, avg.latitude, avg.height)
    const top = Cartesian3.fromRadians(
      avg.longitude,
      avg.latitude,
      avg.height + FIELD_CALLOUT_LINE_HEIGHT_METERS
    )

    const ds = soilFiledDataSource
    const idSuffix = fieldId != null ? String(fieldId) : Cesium.createGuid()

    const commonProps = new PropertyBag({
      id: new ConstantProperty(fieldId),
      name: new ConstantProperty(nameText),
      isFieldCallout: new ConstantProperty(true)
    })

    const lineColor = Color.fromCssColorString('#5EDCFF').withAlpha(0.9)

    const calloutDistanceDisplay = new DistanceDisplayCondition(
      0,
      FIELD_CALLOUT_MAX_DISPLAY_DISTANCE_METERS
    )

    ds.entities.add({
      id: `field-callout-${idSuffix}`,
      position: top,
      polyline: {
        positions: [bottom, top],
        width: 2.4,
        material: new Cesium.PolylineGlowMaterialProperty({
          color: lineColor,
          glowPower: 0.26,
          taperPower: 1
        }),
        distanceDisplayCondition: calloutDistanceDisplay
      },
      label: {
        text: nameText,
        font: 'bold 15px "Microsoft YaHei","Source Han Sans SC","Noto Sans SC",sans-serif',
        fillColor: Color.WHITE,
        outlineColor: Color.fromCssColorString('#5EE8FF'),
        outlineWidth: 2,
        style: LabelStyle.FILL_AND_OUTLINE,
        showBackground: true,
        backgroundColor: Color.fromCssColorString('rgba(6, 28, 48, 0.88)'),
        backgroundPadding: new Cartesian2(14, 9),
        horizontalOrigin: HorizontalOrigin.CENTER,
        verticalOrigin: VerticalOrigin.BOTTOM,
        disableDepthTestDistance: Number.POSITIVE_INFINITY,
        scale: 0.96,
        scaleByDistance: new NearFarScalar(800, 1.05, 12000, 0.68),
        distanceDisplayCondition: calloutDistanceDisplay
      },
      properties: commonProps
    } as any)

    // ds.entities.add({
    //   id: `field-callout-anchor-${idSuffix}`,
    //   position: bottom,
    //   point: {
    //     pixelSize: 9,
    //     color: Color.fromCssColorString('#00E8FF').withAlpha(0.95),
    //     outlineColor: Color.fromCssColorString('#B6FBFF').withAlpha(0.55),
    //     outlineWidth: 2,
    //     disableDepthTestDistance: Number.POSITIVE_INFINITY,
    //     scaleByDistance: new NearFarScalar(400, 1, 10000, 0.48),
    //     // distanceDisplayCondition: calloutDistanceDisplay
    //   },
    //   properties: commonProps
    // } as any)
  }

  const applyGlowBoundary = (entity: any, highlight: boolean, style?: FieldStyle) => {
    if (!entity?.polygon?.hierarchy) return
    const now = JulianDate.now()
    const hierarchy = entity.polygon.hierarchy?.getValue?.(now)
    const positions = hierarchy?.positions
    if (!positions || positions.length < 2) return

    const strokeColor = highlight
      ? Color.fromCssColorString('#00F5FF').withAlpha(1)
      : (style?.stroke || defaultFieldStyle.stroke)
    const width = highlight ? 6 : (style?.strokeWidth || defaultFieldStyle.strokeWidth)
    const glowPower = highlight ? 0.32 : 0.2

    // 使用 PolylineGlowMaterialProperty 让地块边界在遥感底图上更易识别
    entity.polyline = {
      positions: [...positions, positions[0]],
      clampToGround: true,
      width,
      material: new Cesium.PolylineGlowMaterialProperty({
        color: strokeColor,
        glowPower,
        taperPower: 0.9
      })
    } as any
  }

  const isEntityFromSoilDataSource = (entity: any) => {
    if (!entity) return false
    return soilFiledDataSource.entities.values.some((item) => item === entity)
  }

  const applyPlanFieldHighlight = (entity: any) => {
    if (!entity?.polygon) return
    if (prescriptionPresentation) {
      applyEntityStyle(entity)
      return
    }
    entity.polygon.material = Color.fromCssColorString('#FFE15D').withAlpha(0.2) as any
    entity.polygon.outline = false as any
    applyGlowBoundary(entity, true)
  }

  const clearPlanFieldHighlights = () => {
    for (const entity of planHighlightEntities) {
      applyEntityStyle(entity, false)
    }
    planHighlightEntities.length = 0
    boundViewer?.scene.requestRender()
  }

  const highlightFieldsByIds = (ids: (string | number)[]) => {
    clearPlanFieldHighlights()
    for (const id of ids) {
      const entity = findEntityByFieldId(id)
      if (!entity) continue
      applyPlanFieldHighlight(entity)
      planHighlightEntities.push(entity)
    }
    boundViewer?.scene.requestRender()
  }

  const clearSelectedHighlight = () => {
    if (selectedEntity) {
      applyEntityStyle(selectedEntity, false)
      selectedEntity = null
    }
  }

  const applyPrescriptionPresentation = () => {
    soilFiledDataSource.entities.values.forEach((entity) => {
      if (entity.polygon) applyEntityStyle(entity)
      if (entity.properties?.isFieldCallout?.getValue?.(JulianDate.now())) {
        entity.show = prescriptionPresentation ? prescriptionLabelsVisible : true
      }
    })
    boundViewer?.scene.requestRender()
  }

  /** M3M result-only visual mode; Field entities remain loaded and authoritative. */
  const setPrescriptionPresentation = (
    active: boolean, options?: { boundariesVisible?: boolean; labelsVisible?: boolean }
  ) => {
    prescriptionPresentation = active
    prescriptionBoundariesVisible = options?.boundariesVisible !== false
    prescriptionLabelsVisible = options?.labelsVisible === true
    clearSelectedHighlight()
    applyPrescriptionPresentation()
  }

  const findEntityByFieldId = (id: number | string) => {
    const targetId = normalizeFieldId(id)
    if (!targetId) return null
    const now = JulianDate.now()
    let fallback: any = null
    let largest: any = null
    let largestArea = -1
    for (const entity of soilFiledDataSource.entities.values) {
      const vid = entity?.properties?.id?.getValue?.(now)
      if (!isSameFieldId(vid, targetId)) continue
      if (entity.polygon) {
        const positions = entity.polygon.hierarchy?.getValue(now)?.positions || []
        const points = positions.map((position: Cartesian3) => Cartographic.fromCartesian(position))
        const area = Math.abs(points.reduce((sum: number, point: Cartographic, index: number) => {
          const next = points[(index + 1) % points.length]
          return sum + point.longitude * next.latitude - next.longitude * point.latitude
        }, 0))
        if (area > largestArea) { largest = entity; largestArea = area }
      }
      fallback = entity
    }
    return largest || fallback
  }

  /** 点选标签/折线/锚点时解析为可高亮的多边形实体 */
  const resolvePolygonEntityForPick = (entity: any) => {
    if (!entity) return null
    if (entity.polygon) return entity
    const now = JulianDate.now()
    const fid = entity.properties?.id?.getValue?.(now)
    if (fid == null) return null
    return findEntityByFieldId(fid)
  }

  const pickSoilFieldAt = (viewer: Viewer, position: Cartesian2): SoilFieldPickResult | null => {
    const picked = viewer.scene.pick(position)
    const rawEntity = picked?.id
    if (!isEntityFromSoilDataSource(rawEntity)) return null

    const entity = resolvePolygonEntityForPick(rawEntity)
    if (!entity?.polygon) return null

    const now = JulianDate.now()
    const idValue = entity?.properties?.id?.getValue?.(now)
    const nameRaw = entity?.properties?.name?.getValue?.(now)
    const name =
      nameRaw != null && String(nameRaw).trim() !== '' ? String(nameRaw).trim() : '未命名田块'
    return { id: idValue ?? null, name, entity }
  }

  /**
   * 按田块主键在已加载的 GeoJSON 数据源中查找实体并设为当前高亮（不触发 onEntityClick）。
   * @returns 高亮成功时返回实体，未找到则返回 null
   */
  const selectFieldById = (id: number | string | null | undefined) => {
    if (id == null || id === '') return null
    const entity = findEntityByFieldId(id)
    if (!entity) return null
    clearSelectedHighlight()
    selectedEntity = entity
    applyEntityStyle(entity, true)
    return entity
  }

  const setupClickInteraction = (viewer: Viewer) => {
    if (!enableClick && !enableContextMenu) return
    destroyClickInteraction()
    boundViewer = viewer

    canvasContextMenuPrevent = (e: Event) => e.preventDefault()
    boundCanvas = viewer.scene.canvas
    boundCanvas.addEventListener('contextmenu', canvasContextMenuPrevent)

    clickHandler = new ScreenSpaceEventHandler(viewer.scene.canvas)

    if (enableClick) {
      clickHandler.setInputAction((movement: { position: Cartesian2 }) => {
        if (prescriptionPresentation) return
        if (!isFieldMapInteractionEnabled()) return

        const pick = pickSoilFieldAt(viewer, movement.position)
        if (!pick) {
          clearSelectedHighlight()
          onEntityUnselect?.()
          return
        }

        const { entity, id } = pick

        // 同一地块二次点击 -> 取消高亮
        if (selectedEntity === entity) {
          clearSelectedHighlight()
          onEntityUnselect?.()
          return
        }

        clearSelectedHighlight()
        selectedEntity = entity
        applyEntityStyle(entity, true)
        onEntityClick?.({ id, name: pick.name, entity })
      }, ScreenSpaceEventType.LEFT_CLICK)
    }

    if (enableContextMenu && onEntityContextMenu) {
      clickHandler.setInputAction((movement: { position: Cartesian2 }) => {
        if (prescriptionPresentation) return
        if (!isFieldMapInteractionEnabled()) return

        const pick = pickSoilFieldAt(viewer, movement.position)
        if (!pick) return

        clearSelectedHighlight()
        selectedEntity = pick.entity
        applyEntityStyle(pick.entity, true)

        onEntityContextMenu({
          ...pick,
          screenPosition: { x: movement.position.x, y: movement.position.y }
        })
      }, ScreenSpaceEventType.RIGHT_CLICK)
    }
  }

  const destroyClickInteraction = () => {
    if (clickHandler) {
      clickHandler.destroy()
      clickHandler = null
    }
    if (boundCanvas && canvasContextMenuPrevent) {
      boundCanvas.removeEventListener('contextmenu', canvasContextMenuPrevent)
    }
    boundCanvas = null
    canvasContextMenuPrevent = null
    boundViewer = null
  }

  return {
    loading,
    getSoilFieldDataSource: () => soilFiledDataSource,
    loadSoilFieldData,
    setupClickInteraction,
    destroyClickInteraction,
    clearSelectedHighlight,
    selectFieldById,
    findEntityByFieldId,
    highlightFieldsByIds,
    clearPlanFieldHighlights,
    setPrescriptionPresentation
  }
}

