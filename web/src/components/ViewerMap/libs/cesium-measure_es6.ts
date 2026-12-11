//@ts-nocheck
import * as Cesium from "cesium";

export interface WGS84Position {
  lng: number;
  lat: number;
  alt?: number;
  lon?: number;
}

export interface MeasureStyle {
  width?: number;
  material?: Cesium.MaterialProperty | Cesium.Color;
  clampToGround?: boolean;
}

export interface LineMeasureOptions extends MeasureStyle {
  callback?: (positions: WGS84Position[], entity: Cesium.Entity) => void;
}

export interface AreaMeasureOptions extends MeasureStyle {
  callback?: (positions: WGS84Position[], entity: Cesium.Entity) => void;
}

export interface TriangleMeasureOptions {
  style?: Required<Pick<MeasureStyle, "width" | "material">>;
  callback?: (entities: {
    directLine: Cesium.Entity;
    heightLine: Cesium.Entity;
    horizontalLine: Cesium.Entity;
  }) => void;
}

export interface CoordinateMeasureOptions {
  callback?: (position: WGS84Position, entity: Cesium.Entity) => void;
}

export interface ElevationMeasureOptions {
  callback?: (elevation: number, position: WGS84Position, entity: Cesium.Entity) => void;
}

export interface MeasureOptions {
  layerName?: string;
}

export class CesiumMeasure {
  private readonly viewer: Cesium.Viewer;
  private readonly drawLayer: Cesium.CustomDataSource;
  private handlers: Cesium.ScreenSpaceEventHandler[] = [];

  constructor(viewer: Cesium.Viewer, options: MeasureOptions = {}) {
    if (!(viewer instanceof Cesium.Viewer)) {
      throw new Error("CesiumMeasure: viewer must be an instance of Cesium.Viewer.");
    }
    this.viewer = viewer;
    this.drawLayer = new Cesium.CustomDataSource(options.layerName ?? "measureLayer");
    this.viewer.dataSources.add(this.drawLayer);
  }

  public clear(): void {
    this.destroyHandlers();
    this.drawLayer.entities.removeAll();
  }

  public destroy(): void {
    this.clear();
    this.viewer.dataSources.remove(this.drawLayer, true);
  }

  public transformWGS84ToCartesian(position?: WGS84Position, alt?: number): Cesium.Cartesian3 {
    if (!position) {
      return Cesium.Cartesian3.ZERO;
    }
    const height = alt ?? position.alt ?? 0;
    return Cesium.Cartesian3.fromDegrees(
      position.lng ?? position.lon ?? 0,
      position.lat,
      height,
      Cesium.Ellipsoid.WGS84
    );
  }

  public transformWGS84ArrayToCartesianArray(
    wgs84Array: WGS84Position[] = [],
    alt?: number
  ): Cesium.Cartesian3[] {
    return wgs84Array.map((item) => this.transformWGS84ToCartesian(item, alt));
  }

  public transformCartesianToWGS84(cartesian?: Cesium.Cartesian3): WGS84Position {
    if (!cartesian) {
      return { lng: 0, lat: 0, alt: 0 };
    }
    const cartographic = Cesium.Ellipsoid.WGS84.cartesianToCartographic(cartesian);
    return {
      lng: Cesium.Math.toDegrees(cartographic.longitude),
      lat: Cesium.Math.toDegrees(cartographic.latitude),
      alt: cartographic.height
    };
  }

  public transformCartesianArrayToWGS84Array(cartesianArray: Cesium.Cartesian3[] = []): WGS84Position[] {
    return cartesianArray.map((item) => this.transformCartesianToWGS84(item));
  }

  public transformWGS84ToCartographic(position?: WGS84Position): Cesium.Cartographic {
    if (!position) {
      return Cesium.Cartographic.ZERO;
    }
    return Cesium.Cartographic.fromDegrees(position.lng ?? position.lon ?? 0, position.lat, position.alt ?? 0);
  }

  public getCartesian3FromPixel(px: Cesium.Cartesian2): Cesium.Cartesian3 | null {
    if (!px) {
      return null;
    }
    const scene = this.viewer.scene;
    const picks = scene.drillPick(px);
    let cartesian: Cesium.Cartesian3 | null = null;

    let isOn3dTiles = false;
    let isOnTerrain = false;
    for (const pick of picks) {
      if (
        (pick && pick.primitive instanceof Cesium.Cesium3DTileFeature) ||
        (pick && pick.primitive instanceof Cesium.Cesium3DTileset) ||
        (pick && pick.primitive instanceof Cesium.Model)
      ) {
        isOn3dTiles = true;
        break;
      }
    }

    if (isOn3dTiles && scene.pickPositionSupported) {
      cartesian = scene.pickPosition(px) ?? null;
      if (cartesian) {
        const cartographic = Cesium.Cartographic.fromCartesian(cartesian);
        if (cartographic.height < 0) {
          cartographic.height = 0;
        }
        cartesian = this.transformWGS84ToCartesian({
          lng: Cesium.Math.toDegrees(cartographic.longitude),
          lat: Cesium.Math.toDegrees(cartographic.latitude),
          alt: cartographic.height
        });
      }
    }

    const usingEllipsoidTerrain = this.viewer.terrainProvider instanceof Cesium.EllipsoidTerrainProvider;

    if (!isOn3dTiles && !usingEllipsoidTerrain) {
      const ray = scene.camera.getPickRay(px);
      if (!ray) {
        return null;
      }
      cartesian = scene.globe.pick(ray, scene) ?? null;
      isOnTerrain = !!cartesian;
    }

    if (!isOn3dTiles && !isOnTerrain && usingEllipsoidTerrain) {
      cartesian = scene.camera.pickEllipsoid(px, scene.globe.ellipsoid) ?? null;
    }

    if (!cartesian) {
      return null;
    }

    const position = this.transformCartesianToWGS84(cartesian);
    if ((position.alt ?? 0) < 0) {
      return this.transformWGS84ToCartesian(position, 0.1);
    }
    return cartesian;
  }

  public getPositionDistance(positions: WGS84Position[]): number {
    let distance = 0;
    for (let i = 0; i < positions.length - 1; i++) {
      const point1 = this.transformWGS84ToCartographic(positions[i]);
      const point2 = this.transformWGS84ToCartographic(positions[i + 1]);
      const geodesic = new Cesium.EllipsoidGeodesic();
      geodesic.setEndPoints(point1, point2);
      const surfaceDistance = geodesic.surfaceDistance;
      const segment = Math.sqrt(
        surfaceDistance * surfaceDistance + Math.pow((point2.height ?? 0) - (point1.height ?? 0), 2)
      );
      distance += segment;
    }
    return Number(distance.toFixed(3));
  }

  public getPositionsArea(positions: WGS84Position[]): number {
    if (positions.length < 3) {
      return 0;
    }
    const ring = [...positions, positions[0]];
    const ellipsoid = Cesium.Ellipsoid.WGS84;
    let area2 = 0;
    for (let i = 1; i < ring.length; i++) {
      const previous = ellipsoid.cartographicToCartesian(this.transformWGS84ToCartographic(ring[i - 1]));
      const current = ellipsoid.cartographicToCartesian(this.transformWGS84ToCartographic(ring[i]));
      area2 += previous.x * current.y - current.x * previous.y;
    }
    return Number(Math.abs(area2).toFixed(2));
  }

  public drawLineMeasureGraphics(options: LineMeasureOptions = {}): void {
    const positions: Cesium.Cartesian3[] = [];
    const lineEntity = new Cesium.Entity();
    const style = this.createLineStyle(options);
    const handler = this.createHandler();

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const cartesian = this.getCartesian3FromPixel(movement.position);
      if (!cartesian) {
        return;
      }
      if (positions.length === 0) {
        positions.push(cartesian.clone());
      }
      this.addDistanceInfoPoint(cartesian, positions);
      positions.push(cartesian.clone());
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.MotionEvent) => {
      const cartesian = this.getCartesian3FromPixel(movement.endPosition);
      if (!cartesian || positions.length < 2) {
        return;
      }
      positions.pop();
      positions.push(cartesian.clone());
    }, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const cartesian = this.getCartesian3FromPixel(movement.position);
      if (cartesian) {
        this.addDistanceInfoPoint(cartesian, positions);
      }
      this.removeHandler(handler);
      options.callback?.(this.transformCartesianArrayToWGS84Array(positions), lineEntity);
    }, Cesium.ScreenSpaceEventType.RIGHT_CLICK);

    lineEntity.polyline = {
      ...style,
      positions: new Cesium.CallbackProperty(() => positions, false)
    };

    this.drawLayer.entities.add(lineEntity);
  }

  public drawAreaMeasureGraphics(options: AreaMeasureOptions = {}): void {
    const positions: Cesium.Cartesian3[] = [];
    const polygon = new Cesium.PolygonHierarchy();
    const polygonEntity = new Cesium.Entity();
    const style = this.createLineStyle(options);
    const handler = this.createHandler();
    let polygonObject: Cesium.Entity | null = null;

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const cartesian = this.getCartesian3FromPixel(movement.position);
      if (!cartesian) {
        return;
      }
      if (positions.length === 0) {
        positions.push(cartesian.clone());
        polygon.positions.push(cartesian.clone());
      }
      positions.push(cartesian.clone());
      polygon.positions.push(cartesian.clone());
      if (!polygonObject) {
        polygonEntity.polyline = {
          ...style,
          positions: new Cesium.CallbackProperty(() => positions, false)
        };
        polygonEntity.polygon = {
          hierarchy: new Cesium.CallbackProperty(() => polygon, false),
          material: Cesium.Color.WHITE.withAlpha(0.1),
          clampToGround: options.clampToGround ?? false
        };
        polygonObject = this.drawLayer.entities.add(polygonEntity);
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.MotionEvent) => {
      const cartesian = this.getCartesian3FromPixel(movement.endPosition);
      if (!cartesian || positions.length < 2) {
        return;
      }
      positions.pop();
      positions.push(cartesian.clone());
      polygon.positions.pop();
      polygon.positions.push(cartesian.clone());
    }, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

    handler.setInputAction(() => {
      this.removeHandler(handler);
      if (positions.length > 2) {
        positions.push(positions[0].clone());
        this.addAreaInfoPoint(positions[0], positions);
      }
      if (polygonObject) {
        options.callback?.(this.transformCartesianArrayToWGS84Array(positions), polygonObject);
      }
    }, Cesium.ScreenSpaceEventType.RIGHT_CLICK);
  }

  public drawTrianglesMeasureGraphics(options: TriangleMeasureOptions = {}): void {
    const style = options.style ?? {
      width: 3,
      material: Cesium.Color.BLUE.withAlpha(0.5)
    };
    const directEntity = new Cesium.Entity();
    const heightEntity = new Cesium.Entity();
    const horizontalEntity = new Cesium.Entity();
    const positions: Cesium.Cartesian3[] = [];
    const heightLine: Cesium.Cartesian3[] = [];
    const horizontalLine: Cesium.Cartesian3[] = [];
    const handler = this.createHandler();

    const getHeightDelta = (start?: Cesium.Cartesian3, end?: Cesium.Cartesian3): string => {
      if (!start || !end || Cesium.Cartesian3.equals(start, end)) {
        return "0.00";
      }
      const startC = Cesium.Cartographic.fromCartesian(start);
      const endC = Cesium.Cartographic.fromCartesian(end);
      return ((endC.height ?? 0) - (startC.height ?? 0)).toFixed(2);
    };

    const computeHorizontalPoint = (linePoints: Cesium.Cartesian3[]): Cesium.Cartesian3 => {
      const start = Cesium.Cartographic.fromCartesian(linePoints[0]);
      const end = Cesium.Cartographic.fromCartesian(linePoints[1]);
      return Cesium.Cartesian3.fromDegrees(
        Cesium.Math.toDegrees(start.longitude),
        Cesium.Math.toDegrees(start.latitude),
        end.height
      );
    };

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const position = this.getCartesian3FromPixel(movement.position);
      if (!position) {
        return;
      }
      if (positions.length === 0) {
        positions.push(position.clone(), position.clone());
        heightLine.push(position.clone(), position.clone());
      } else {
        this.removeHandler(handler);
        options.callback?.({
          directLine: directEntity,
          heightLine: heightEntity,
          horizontalLine: horizontalEntity
        });
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.MotionEvent) => {
      const position = this.getCartesian3FromPixel(movement.endPosition);
      if (!position || positions.length === 0) {
        return;
      }
      positions.pop();
      positions.push(position.clone());
      const horizontalPoint = computeHorizontalPoint(positions);

      heightLine.pop();
      heightLine.push(horizontalPoint.clone());

      horizontalLine.length = 0;
      horizontalLine.push(position.clone(), horizontalPoint.clone());
    }, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

    directEntity.polyline = {
      positions: new Cesium.CallbackProperty(() => positions, false),
      ...style
    };
    directEntity.position = new Cesium.CallbackProperty(() => positions[0], false);
    directEntity.point = {
      pixelSize: 5,
      outlineColor: Cesium.Color.BLUE,
      outlineWidth: 5
    };
    directEntity.label = {
      text: new Cesium.CallbackProperty(() => {
        const distance = this.getPositionDistance(this.transformCartesianArrayToWGS84Array(positions));
        return `直线:${distance}米`;
      }, false),
      show: true,
      showBackground: true,
      font: "14px monospace",
      horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
      verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
      pixelOffset: new Cesium.Cartesian2(50, -100)
    };

    heightEntity.polyline = {
      positions: new Cesium.CallbackProperty(() => heightLine, false),
      ...style
    };
    heightEntity.position = new Cesium.CallbackProperty(() => horizontalLine[1], false);
    heightEntity.point = {
      pixelSize: 5,
      outlineColor: Cesium.Color.BLUE,
      outlineWidth: 5
    };
    heightEntity.label = {
      text: new Cesium.CallbackProperty(() => `高度:${getHeightDelta(heightLine[0], heightLine[1])}米`, false),
      show: true,
      showBackground: true,
      font: "14px monospace",
      horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
      verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
      pixelOffset: new Cesium.Cartesian2(-20, 100)
    };

    horizontalEntity.polyline = {
      positions: new Cesium.CallbackProperty(() => horizontalLine, false),
      ...style
    };
    horizontalEntity.position = new Cesium.CallbackProperty(() => positions[1], false);
    horizontalEntity.point = {
      pixelSize: 5,
      outlineColor: Cesium.Color.BLUE,
      outlineWidth: 5
    };
    horizontalEntity.label = {
      text: new Cesium.CallbackProperty(() => {
        const distance = this.getPositionDistance(this.transformCartesianArrayToWGS84Array(horizontalLine));
        return `水平距离:${distance}米`;
      }, false),
      show: true,
      showBackground: true,
      font: "14px monospace",
      horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
      verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
      pixelOffset: new Cesium.Cartesian2(-150, -20)
    };

    this.drawLayer.entities.add(horizontalEntity);
    this.drawLayer.entities.add(heightEntity);
    this.drawLayer.entities.add(directEntity);
  }

  public drawCoordinateMeasureGraphics(options: CoordinateMeasureOptions = {}): void {
    const handler = this.createHandler();

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const position = this.getCartesian3FromPixel(movement.position);
      if (!position) {
        return;
      }

      const wgs84 = this.transformCartesianToWGS84(position);
      const labelEntity = new Cesium.Entity();
      labelEntity.position = position;
      labelEntity.point = {
        pixelSize: 10,
        outlineColor: Cesium.Color.BLUE,
        outlineWidth: 5
      };
      labelEntity.label = {
        text: `经度:${(wgs84.lng ?? 0).toFixed(6)}\n纬度:${(wgs84.lat ?? 0).toFixed(6)}\n高程:${(wgs84.alt ?? 0).toFixed(2)}米`,
        show: true,
        showBackground: true,
        font: "14px monospace",
        horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
        verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
        pixelOffset: new Cesium.Cartesian2(12, -22)
      };

      this.drawLayer.entities.add(labelEntity);
      this.removeHandler(handler);
      options.callback?.(wgs84, labelEntity);
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);
  }

  public drawElevationMeasureGraphics(options: ElevationMeasureOptions = {}): void {
    const handler = this.createHandler();

    handler.setInputAction((movement: Cesium.ScreenSpaceEventHandler.PositionedEvent) => {
      const position = this.getCartesian3FromPixel(movement.position);
      if (!position) {
        return;
      }

      const wgs84 = this.transformCartesianToWGS84(position);
      const elevation = Number((wgs84.alt ?? 0).toFixed(2));
      const labelEntity = new Cesium.Entity();
      labelEntity.position = position;
      labelEntity.point = {
        pixelSize: 10,
        outlineColor: Cesium.Color.BLUE,
        outlineWidth: 5
      };
      labelEntity.label = {
        text: `高程:${elevation.toFixed(2)}米`,
        show: true,
        showBackground: true,
        font: "14px monospace",
        horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
        verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
        pixelOffset: new Cesium.Cartesian2(12, -22)
      };

      this.drawLayer.entities.add(labelEntity);
      this.removeHandler(handler);
      options.callback?.(elevation, wgs84, labelEntity);
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);
  }

  protected createLineStyle(options: MeasureStyle): Required<MeasureStyle> {
    return {
      width: options.width ?? 5,
      material: options.material ?? Cesium.Color.BLUE.withAlpha(0.8),
      clampToGround: options.clampToGround ?? false
    };
  }

  protected createHandler(): Cesium.ScreenSpaceEventHandler {
    const handler = new Cesium.ScreenSpaceEventHandler(this.viewer.scene.canvas);
    this.handlers.push(handler);
    return handler;
  }

  protected removeHandler(handler: Cesium.ScreenSpaceEventHandler): void {
    if (!handler.isDestroyed()) {
      handler.destroy();
    }
    this.handlers = this.handlers.filter((item) => item !== handler);
  }

  protected destroyHandlers(): void {
    for (const handler of this.handlers) {
      if (!handler.isDestroyed()) {
        handler.destroy();
      }
    }
    this.handlers = [];
  }

  private addDistanceInfoPoint(position: Cesium.Cartesian3, positions: Cesium.Cartesian3[]): void {
    const labelEntity = new Cesium.Entity();
    labelEntity.position = position;
    labelEntity.point = {
      pixelSize: 10,
      outlineColor: Cesium.Color.BLUE,
      outlineWidth: 5
    };
    labelEntity.label = {
      text: `${(this.getPositionDistance(this.transformCartesianArrayToWGS84Array(positions)) / 1000).toFixed(4)}公里`,
      show: true,
      showBackground: true,
      font: "14px monospace",
      horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
      verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
      pixelOffset: new Cesium.Cartesian2(-20, -80)
    };
    this.drawLayer.entities.add(labelEntity);
  }

  private addAreaInfoPoint(position: Cesium.Cartesian3, positions: Cesium.Cartesian3[]): void {
    const labelEntity = new Cesium.Entity();
    labelEntity.position = position;
    labelEntity.point = {
      pixelSize: 10,
      outlineColor: Cesium.Color.BLUE,
      outlineWidth: 5
    };
    labelEntity.label = {
      text: `${(this.getPositionsArea(this.transformCartesianArrayToWGS84Array(positions)) / 1000000).toFixed(4)}平方公里`,
      show: true,
      showBackground: true,
      font: "14px monospace",
      horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
      verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
      pixelOffset: new Cesium.Cartesian2(-20, -50)
    };
    this.drawLayer.entities.add(labelEntity);
  }
}

export default CesiumMeasure;
