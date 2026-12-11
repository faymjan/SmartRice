/*
 * @Author: Xi Weidong
 * @Date: 2025-10-16 20:05:34
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2025-10-16 22:51:52
 * @Description:
 * @FilePath: \four_screen_system-web_v2\src\components\viewer-map\UavRealtimeController.js
 */
// 专注于：单个飞机模型（Entity.model）的平滑移动控制
/**
  使用示例：
    // 需要为每个无人机单独创建 controller 并传入 viewer
	const controller1 = new UavRealtimeController(viewer, { modelUrl: 'url1' });
	controller1.addSample(dataPoint1_for_uav1);

	const controller2 = new UavRealtimeController(viewer, { modelUrl: 'url2' });
	controller2.addSample(dataPoint1_for_uav2);
 */
import * as Cesium from "cesium";
import { appLogger } from "@/utils/logger";

class UavRealtimeController {
  /**
   * @param {Cesium.Viewer} viewer 已初始化的 viewer
   * @param {Object} options 配置参数
   * @param {string} options.modelUrl 模型文件地址
   * @param {string} options.labelText 标签文字
   */
  constructor(viewer, options) {
    // if (!options?.modelUrl) {
    //   throw new Error("请传入模型文件地址！");
    // }
    this.viewer = viewer;
    this.entity = null;
    this.positionProperty = null;
    this.start = null;
    this.stop = null;
    this.ensureEntity(options);
  }

  // 确保实体与位置属性创建
  ensureEntity(options) {
    options = options || {};
    const modelUrl = options.modelUrl || "./models/Cesium_Air.glb";
	appLogger.debug('modelUrl::', modelUrl);
    const labelText = options.labelText || "";
    if (this.entity && this.positionProperty) return;
    this.positionProperty = new Cesium.SampledPositionProperty();
    this.positionProperty.forwardExtrapolationType =
      Cesium.ExtrapolationType.HOLD;
    this.positionProperty.backwardExtrapolationType =
      Cesium.ExtrapolationType.HOLD;
    this.positionProperty.forwardExtrapolationDuration = 0;
    this.positionProperty.backwardExtrapolationDuration = 0;
    this.positionProperty.setInterpolationOptions({
      interpolationDegree: 2,
      interpolationAlgorithm: Cesium.LagrangePolynomialApproximation,
    });
    const orientationProperty = new Cesium.VelocityOrientationProperty(
      this.positionProperty
    );
    this.entity = this.viewer.entities.add({
      availability: undefined,
      position: this.positionProperty,
      orientation: orientationProperty,
      model: {
        uri: modelUrl,
        minimumPixelSize: 64,
        maximumScale: 20000,
        scale: 1.0,
      },
      path: {
        resolution: 1,
        material: Cesium.Color.YELLOW,
        width: 3,
        leadTime: 0,
        trailTime: Number.POSITIVE_INFINITY,
      },
      label: {
        text: labelText, //'UAV',
        font: "12pt sans-serif",
        pixelOffset: new Cesium.Cartesian2(0, -50),
        fillColor: Cesium.Color.WHITE,
        outlineColor: Cesium.Color.BLACK,
        outlineWidth: 2,
        style: Cesium.LabelStyle.FILL_AND_OUTLINE,
        showBackground: true,
        backgroundColor: new Cesium.Color(0.165, 0.165, 0.165, 0.65),
      },
    });
    // this.viewer.trackedEntity = this.entity
  }

  // 增量追加样本点，并驱动时钟窗口
  addSample(point) {
    // 1. 解析服务器时间（UTC）
    const serverTime = new Date(point.time);
    // 2. 获取前端接收时间（本地时间）
    const receiveTime = new Date();
    // 3. 计算网络延迟（用于修正时间戳）
    const delay = receiveTime - serverTime + 500;
    // 4. 生成Cesium可用的时间戳（推荐使用前端接收时间，或修正后的服务器时间）
    // 方式一：使用前端接收时间（确保与本地渲染时间同步）
    // const cesiumTime = Cesium.JulianDate.fromDate(receiveTime);
    // 方式二：使用修正延迟后的服务器时间（适合对服务器时间强依赖的场景）
    const correctedTime = new Date(serverTime.getTime() + delay);
    // const cesiumTime = Cesium.JulianDate.fromDate(correctedTime);

    const t = Cesium.JulianDate.fromDate(correctedTime);
    const pos = Cesium.Cartesian3.fromDegrees(
      point.longitude,
      point.latitude,
      point.height || 0
    );
    this.positionProperty.addSample(t, pos);
    if (!this.start) this.start = t;
    this.stop = t;
    if (this.entity) {
      const intervals = new Cesium.TimeIntervalCollection();
      intervals.addInterval(
        new Cesium.TimeInterval({ start: this.start, stop: this.stop })
      );
      this.entity.availability = intervals;
    }
    this.viewer.clock.startTime = this.start.clone();
    this.viewer.clock.stopTime = this.stop.clone();
    if (!this.viewer.clock.shouldAnimate)
      this.viewer.clock.shouldAnimate = true;
  }

  destroy() {
    if (this.viewer) this.viewer.clock.shouldAnimate = false;
    this.viewer.entities.remove(this.entity);
    this.entity = null;
    this.positionProperty = null;
    this.start = null;
    this.stop = null;
    this.viewer = null;
  }
}

export default UavRealtimeController;
