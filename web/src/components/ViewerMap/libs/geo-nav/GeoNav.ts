import {
  Cartesian2,
  Cartographic,
  Math as CesiumMath,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  Viewer
} from "cesium";
import GeoNavViewModel, { type GeoNavState } from "./GeoNavViewModel";

type ItemKey = keyof GeoNavState;

const ITEM_META: Array<{ key: ItemKey; name: string; unit: string }> = [
  { key: "longitude", name: "经度", unit: "" },
  { key: "latitude", name: "纬度", unit: "" },
  { key: "altitude", name: "海拔", unit: "米" },
  { key: "level", name: "层级", unit: "" },
  { key: "heading", name: "方向", unit: "°" },
  { key: "pitch", name: "俯仰角", unit: "°" },
  { key: "cameraHeight", name: "视高", unit: "米" },
  { key: "frameRate", name: "FPS", unit: "" }
];

const LEVEL_HEIGHT_TABLE: Array<{ level: number; maxHeight: number }> = [
  { level: 1, maxHeight: 20_000_000 },
  { level: 2, maxHeight: 10_000_000 },
  { level: 3, maxHeight: 5_000_000 },
  { level: 4, maxHeight: 2_500_000 },
  { level: 5, maxHeight: 1_300_000 },
  { level: 6, maxHeight: 650_000 },
  { level: 7, maxHeight: 320_000 },
  { level: 8, maxHeight: 160_000 },
  { level: 9, maxHeight: 80_000 },
  { level: 10, maxHeight: 40_000 },
  { level: 11, maxHeight: 20_000 },
  { level: 12, maxHeight: 10_000 },
  { level: 13, maxHeight: 5_000 },
  { level: 14, maxHeight: 2_500 },
  { level: 15, maxHeight: 1_300 },
  { level: 16, maxHeight: 650 },
  { level: 17, maxHeight: 320 },
  { level: 18, maxHeight: 160 }
];

const estimateLevelByHeight = (height: number): number => {
  for (const item of LEVEL_HEIGHT_TABLE) {
    if (height >= item.maxHeight) {
      return item.level;
    }
  }
  return 18;
};

const debounce = <T extends (...args: any[]) => void>(fn: T, delay = 80): T => {
  let timer: number | undefined;
  return ((...args: Parameters<T>) => {
    if (timer) {
      window.clearTimeout(timer);
    }
    timer = window.setTimeout(() => fn(...args), delay);
  }) as T;
};

export default class GeoNav {
  private readonly viewer: Viewer;
  private readonly viewModel: GeoNavViewModel;
  private readonly root: HTMLDivElement;
  private readonly valueNodes: Record<string, HTMLSpanElement> = {};
  private readonly mouseHandler: ScreenSpaceEventHandler;
  private readonly removeCameraChanged: () => void;
  private readonly removePostRender: () => void;
  private destroyed = false;
  private fpsFrameCount = 0;
  private lastFpsSampleTime = performance.now();

  constructor(container: HTMLElement, viewer: Viewer) {
    this.viewer = viewer;
    this.viewModel = new GeoNavViewModel();
    this.root = this.createRoot();
    container.appendChild(this.root);
    this.renderState();

    this.mouseHandler = new ScreenSpaceEventHandler(viewer.canvas);
    this.mouseHandler.setInputAction(
      debounce((event: { endPosition: Cartesian2 }) => this.handleMouseMove(event.endPosition), 120),
      ScreenSpaceEventType.MOUSE_MOVE
    );

    const onCameraChanged = () => this.handleCameraChanged();
    viewer.camera.changed.addEventListener(onCameraChanged);
    this.removeCameraChanged = () => viewer.camera.changed.removeEventListener(onCameraChanged);
    viewer.camera.percentageChanged = 0.01;

    const onPostRender = () => this.handlePostRender();
    viewer.scene.postRender.addEventListener(onPostRender);
    this.removePostRender = () => viewer.scene.postRender.removeEventListener(onPostRender);
  }

  get element(): HTMLDivElement {
    return this.root;
  }

  private createRoot(): HTMLDivElement {
    const wrapper = document.createElement("div");
    wrapper.className = "cesium-geo-nav";
    for (const item of ITEM_META) {
      const itemWrapper = document.createElement("span");
      itemWrapper.className = "info-item";
      itemWrapper.innerHTML = `<span>${item.name}</span><span> : </span>`;
      const value = document.createElement("span");
      value.textContent = "0";
      const unit = document.createElement("span");
      unit.textContent = item.unit ? ` ${item.unit}` : "";
      itemWrapper.appendChild(value);
      itemWrapper.appendChild(unit);
      this.valueNodes[item.key] = value;
      wrapper.appendChild(itemWrapper);
    }
    return wrapper;
  }

  private renderState(): void {
    const state = this.viewModel.state;
    (Object.keys(this.valueNodes) as Array<keyof typeof state>).forEach((key) => {
      this.valueNodes[key].textContent = state[key];
    });
  }

  private handleMouseMove(windowPosition: Cartesian2): void {
    if (this.destroyed) return;
    const ray = this.viewer.camera.getPickRay(windowPosition);
    if (!ray) return;
    const worldPosition = this.viewer.scene.globe.pick(ray, this.viewer.scene);
    if (!worldPosition) return;
    const cartographic = Cartographic.fromCartesian(worldPosition);
    this.viewModel.updateMouse({
      longitude: CesiumMath.toDegrees(cartographic.longitude),
      latitude: CesiumMath.toDegrees(cartographic.latitude),
      altitude: cartographic.height
    });
    this.renderState();
  }

  private handleCameraChanged(): void {
    if (this.destroyed) return;
    const camera = this.viewer.camera;
    const height = camera.positionCartographic.height || 0;
    this.viewModel.updateCamera({
      level: estimateLevelByHeight(height),
      heading: CesiumMath.toDegrees(camera.heading) || 0,
      pitch: CesiumMath.toDegrees(camera.pitch) || 0,
      cameraHeight: height
    });
    this.renderState();
  }

  private handlePostRender(): void {
    if (this.destroyed) return;
    const now = performance.now();
    this.fpsFrameCount += 1;
    const elapsed = now - this.lastFpsSampleTime;
    if (elapsed < 1000) return;
    const fps = ((this.fpsFrameCount * 1000) / elapsed) | 0;
    this.viewModel.updateFps(fps);
    this.fpsFrameCount = 0;
    this.lastFpsSampleTime = now;
    this.renderState();
  }

  isDestroyed(): boolean {
    return this.destroyed;
  }

  destroy(): void {
    if (this.destroyed) return;
    this.destroyed = true;
    this.mouseHandler.destroy();
    this.removeCameraChanged();
    this.removePostRender();
    if (this.root.parentElement) {
      this.root.parentElement.removeChild(this.root);
    }
  }
}

