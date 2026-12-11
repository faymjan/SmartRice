/*
 * @Author: Xi Weidong
 * @Date: 2025-10-16 20:39:31
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2025-10-16 20:42:24
 * @Description: 
 * @FilePath: \four_screen_system-web_v2\src\components\viewer-map\BezierCurve.ts
 */
import * as Cesium from "cesium";

// 计算控制点（可以根据需要调整高度和方向）
export function calculateControlPoints(start: Cesium.Cartesian3, end: Cesium.Cartesian3): Cesium.Cartesian3[] {
  // 计算两点之间的中点
  const midPoint = new Cesium.Cartesian3();
  Cesium.Cartesian3.add(start, end, midPoint);
  Cesium.Cartesian3.multiplyByScalar(midPoint, 0.5, midPoint);

  // 计算两点之间的方向向量
  const direction = new Cesium.Cartesian3();
  Cesium.Cartesian3.subtract(end, start, direction);
  Cesium.Cartesian3.normalize(direction, direction);

  // 计算垂直于方向的向量作为控制点偏移方向
  const up = new Cesium.Cartesian3(0, 0, 1);
  const cross = new Cesium.Cartesian3();
  Cesium.Cartesian3.cross(direction, up, cross);
  Cesium.Cartesian3.normalize(cross, cross);

  // 计算两个控制点，形成一个凸曲线
  const controlPoint1 = new Cesium.Cartesian3();
  const controlPoint2 = new Cesium.Cartesian3();

  // 控制点距离（可以调整这个值来改变曲线的弯曲程度）
  const controlDistance = Cesium.Cartesian3.distance(start, end) * 0.3;

  // 计算第一个控制点
  Cesium.Cartesian3.multiplyByScalar(cross, controlDistance, controlPoint1);
  Cesium.Cartesian3.add(controlPoint1, midPoint, controlPoint1);

  // 计算第二个控制点（与第一个对称）
  Cesium.Cartesian3.multiplyByScalar(cross, -controlDistance, controlPoint2);
  Cesium.Cartesian3.add(controlPoint2, midPoint, controlPoint2);

  return [controlPoint1, controlPoint2];
}

// 计算贝塞尔曲线上的点
export function bezierCurve(start: Cesium.Cartesian3, end: Cesium.Cartesian3, controlPoints: Cesium.Cartesian3[], segments: number = 50) {
  const points = [];
  const [cp1, cp2] = controlPoints;

  // 分段计算贝塞尔曲线上的点
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;

    // 三次贝塞尔曲线公式
    const cx = 3 * (cp1.x - start.x);
    const bx = 3 * (cp2.x - cp1.x) - cx;
    const ax = end.x - start.x - cx - bx;

    const cy = 3 * (cp1.y - start.y);
    const by = 3 * (cp2.y - cp1.y) - cy;
    const ay = end.y - start.y - cy - by;

    const cz = 3 * (cp1.z - start.z);
    const bz = 3 * (cp2.z - cp1.z) - cz;
    const az = end.z - start.z - cz - bz;

    const x = ax * t * t * t + bx * t * t + cx * t + start.x;
    const y = ay * t * t * t + by * t * t + cy * t + start.y;
    const z = az * t * t * t + bz * t * t + cz * t + start.z;

    points.push(new Cesium.Cartesian3(x, y, z));
  }

  return points;
}
