/*
 * @Author: xiweidong 1324156920@qq.com
 * @Date: 2026-04-13 15:32:09
 * @LastEditors: xiweidong 1324156920@qq.com
 * @LastEditTime: 2026-04-13 15:33:15
 * @FilePath: \web\src\components\ViewerMap\MapViewer.ts
 * @Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
 */
import {
    Camera,
    CameraEventType,
    Cartesian2,
    Cartesian3,
    Check,
    ClockRange,
    Color,
    defined,
    Ellipsoid,
    EllipsoidTerrainProvider,
    FeatureDetection,
    Frozen,
    Rectangle,
    RequestScheduler,
    SceneMode,
    ScreenSpaceEventType,
    Viewer,
} from "cesium";
//@ts-ignore
import CesiumModelCachePlugin from "./libs/CesiumModelCachePlugin.js";
import ViewerBackgroundImage from "./assets/viewer-background.png";
//@ts-ignore
import { default as Canvas2Image } from "./libs/canvas2Image.js";
//@ts-ignore
import CursorAnimation from "./libs/CursorAnimation.js";
import viewerCesiumGeoNavMixin from "./libs/geo-nav/viewerCesiumGeoNavMixin";

const shouldEnableModelCache =
    String(import.meta.env.VITE_APP_CESIUM_ENABLE_MODEL_CACHE ?? "true").toLowerCase() === "true";

if (shouldEnableModelCache) {
    const modelCache = new CesiumModelCachePlugin({
        maxAge: 7 * 24 * 60 * 60 * 1000,
        maxSize: 300,
        logEnabled: false
    });
    modelCache.install();
}

//Cesium.js全局配置
// 在创建Viewer之前设置默认视图矩形（中国区域）
Camera.DEFAULT_VIEW_RECTANGLE = Rectangle.fromDegrees(
    73,  // 西经
    18,  // 南纬
    135, // 东经
    53   // 北纬
);
// 设置请求数量限制,避免单台服务器请求阻塞
RequestScheduler.maximumRequestsPerServer = 6;

const defaultValue = (value: any, defaultVal: any) => {
    return value !== undefined ? value : defaultVal;
};

interface ExportSceneOptions {
    size?: [number, number];
    name?: string;
    format?: string;
}

interface Viewer2DInitOptions {
    onViewerCreated?: (viewer: Viewer) => void;
}

interface Viewer3DInitOptions {
    viewRectangle?: [number, number, number, number];
    sceneBackgroundImage?: string | HTMLCanvasElement | ImageBitmap | boolean;
    debug?: boolean;
    msaaSamples?: number;
}

type ViewerConstructorOptions = NonNullable<ConstructorParameters<typeof Viewer>[1]>;

function getOrQueryViewerContainer(container: HTMLElement | string | null | undefined): HTMLElement {
    if (!container) {
        throw new Error("Viewer container is required but was not provided.");
    }

    if (typeof container === "string") {
        const dom = document.getElementById(container);
        if (!dom) {
            throw new Error(`Viewer container element not found by id: "${container}".`);
        }
        return dom;
    }

    if (!(container instanceof HTMLElement)) {
        throw new Error("Viewer container must be an HTMLElement or a valid element id.");
    }

    return container;
}

export function init2DViewer(container: HTMLElement | string, options?: Viewer2DInitOptions) {
    const dom = getOrQueryViewerContainer(container);
    const initOptions = options || {};
    const options2D = {
        animation: false,
        baseLayerPicker: false,
        fullscreenButton: false,
        geocoder: false,
        homeButton: false,
        infoBox: false,
        sceneModePicker: false,
        selectionIndicator: false,
        timeline: true,
        navigationHelpButton: false,
        sceneMode: SceneMode.SCENE2D,
        baseLayer: false,
        terrainProvider: new EllipsoidTerrainProvider({
            ellipsoid: Ellipsoid.WGS84,
        }),
    } as any;
    const viewer = new Viewer(dom, options2D);
    //@ts-ignore
    viewer._cesiumWidget._creditContainer.style.display = "none";
    if (viewer.timeline?.container) {
        (viewer.timeline.container as HTMLElement).style.display = "none";
    }
    initOptions.onViewerCreated?.(viewer);
    return viewer;
}

export function init2HalfDViewer(container: HTMLElement | string, options?: Viewer2DInitOptions) {
    const dom = getOrQueryViewerContainer(container);
    const initOptions = options || {};
    const options2D = {
        animation: false,
        baseLayerPicker: false,
        fullscreenButton: false,
        geocoder: false,
        homeButton: false,
        infoBox: false,
        sceneModePicker: false,
        selectionIndicator: false,
        timeline: true,
        navigationHelpButton: false,
        sceneMode: SceneMode.COLUMBUS_VIEW,
        baseLayer: false,
        terrainProvider: new EllipsoidTerrainProvider({
            ellipsoid: Ellipsoid.WGS84,
        }),
    } as any;
    const viewer = new Viewer(dom, options2D);
    //@ts-ignore
    viewer._cesiumWidget._creditContainer.style.display = "none";
    if (viewer.timeline?.container) {
        (viewer.timeline.container as HTMLElement).style.display = "none";
    }
    initOptions.onViewerCreated?.(viewer);
    return viewer;
}

function buildViewer3DOptions(
    sceneBackgroundImage: Viewer3DInitOptions["sceneBackgroundImage"],
    msaaSamples: number
): ViewerConstructorOptions {
    return {
        animation: false,
        baseLayerPicker: false,
        fullscreenButton: false,
        geocoder: false,
        homeButton: false,
        infoBox: false,
        sceneModePicker: false,
        selectionIndicator: false,
        timeline: false,
        navigationHelpButton: false,
        scene3DOnly: true,
        baseLayer: false,
        terrainProvider: new EllipsoidTerrainProvider({
            ellipsoid: Ellipsoid.WGS84,
        }),
        skyBox: false,
        fullscreenElement: document.body,
        useDefaultRenderLoop: true,
        targetFrameRate: 60,
        showRenderLoopErrors: true,
        automaticallyTrackDataSourceClocks: true,
        contextOptions: {
            webgl: {
                alpha: !!sceneBackgroundImage,
            },
        },
        skyAtmosphere: false,
        shouldAnimate: true,
        msaaSamples: msaaSamples,
        vrButton: false,
    };
}

function applyViewer3DRuntimeOptions(viewer: Viewer, options: Viewer3DInitOptions) {
    //@ts-ignore
    if (FeatureDetection.supportsImageRenderingPixelated()) {
        viewer.resolutionScale = window.devicePixelRatio;
    }
    //@ts-ignore
    viewer.scene.fxaa = true;
    viewer.scene.debugShowFramesPerSecond = !!options.debug;
    viewer.scene.postProcessStages.fxaa.enabled = true;
    viewer.scene.globe.baseColor = new Color(0, 0, 0, 1);
    //@ts-ignore
    viewer._cesiumWidget._creditContainer.style.display = "none";
    viewer.clock.multiplier = 1;
    viewer.clock.shouldAnimate = false;
    viewer.clock.clockRange = ClockRange.CLAMPED;
    viewer.cesiumWidget.screenSpaceEventHandler.removeInputAction(
        ScreenSpaceEventType.LEFT_DOUBLE_CLICK
    );
    viewer.scene.screenSpaceCameraController.zoomEventTypes = [
        CameraEventType.WHEEL,
        CameraEventType.PINCH,
    ];
    viewer.scene.screenSpaceCameraController.tiltEventTypes = [
        CameraEventType.PINCH,
        CameraEventType.RIGHT_DRAG,
    ];
}

function applyViewerBackground(
    container: HTMLElement,
    viewer: Viewer,
    sceneBackgroundImage: Viewer3DInitOptions["sceneBackgroundImage"]
) {
    if (typeof sceneBackgroundImage !== "boolean" && sceneBackgroundImage) {
        container.style.backgroundImage = `url(${sceneBackgroundImage})`;
        container.style.backgroundSize = "100% 100%";
        container.style.backgroundRepeat = "no-repeat";
        viewer.scene.skyBox && (viewer.scene.skyBox.show = false);
        viewer.scene.backgroundColor = new Color(0.0, 0.0, 0.0, 0.0);
    }
}

export function init3DViewer(container: HTMLElement | string, options?: Viewer3DInitOptions) {
    Check.defined("container", container);
    const dom = getOrQueryViewerContainer(container);
    const initOptions: Viewer3DInitOptions = defaultValue(options, Frozen.EMPTY_OBJECT);
    const viewRectangle = defaultValue(initOptions.viewRectangle, [73.55, 3.85, 135.083, 53.55]);
    const sceneBackgroundImage = defaultValue(initOptions.sceneBackgroundImage || ViewerBackgroundImage, false);
    const msaaSamples = defaultValue(initOptions.msaaSamples, 4);
    Camera.DEFAULT_VIEW_RECTANGLE = Rectangle.fromDegrees(...viewRectangle);
    const viewer = new Viewer(dom, buildViewer3DOptions(sceneBackgroundImage, msaaSamples));
    applyViewer3DRuntimeOptions(viewer, initOptions);
    applyViewerBackground(dom, viewer, sceneBackgroundImage);
    return viewer;
}

/**
 * 场景出图
 * @param {Viewer} viewer 三维场景对象
 * @param {Object} [options] 配置参数
 * @param {number[]} [options.size] 导出尺寸,默认为canvas画布宽高
 * @param {string} [options.name] 文件名称,默认时间戳
 * @param {string} [options.format='png'] 图片格式,支持:png;jpeg;gif;bmp
 */
export function exportSceneAsCanvas(viewer: Viewer, options?: ExportSceneOptions) {
    Check.defined("viewer", viewer);
    viewer.render();
    const canvas = viewer.canvas;
    const size = defaultValue(options?.size, [canvas.width, canvas.height]);
    const format = defaultValue(options?.format, "png");
    const name = defaultValue(options?.name, `${Date.now()}`);
    const fileName = `${name}_${size[0]}x${size[1]}`;
    Canvas2Image.saveAsImage(canvas, size[0], size[1], format, fileName);
}

/**
 * 视图同步（3D -> 2D）
 * @param view3D 三维场景对象
 * @param view2D 二维场景对象
 */
export function syncViewer(view3D: Viewer, view2D: Viewer) {
    Check.defined("view3D", view3D);
    Check.defined("view2D", view2D);

    let worldPosition: Cartesian3;
    let distance;

    function _doSync() {
        const viewCenter = new Cartesian2(
            Math.floor(view3D.canvas.clientWidth / 2),
            Math.floor(view3D.canvas.clientHeight / 2)
        );
        const newWorldPosition = view3D.scene.camera.pickEllipsoid(viewCenter);
        if (defined(newWorldPosition)) {
            worldPosition = newWorldPosition;
        }
        distance = Cartesian3.distance(
            worldPosition,
            view3D.scene.camera.positionWC
        );
        view2D.scene.camera.lookAt(
            worldPosition,
            new Cartesian3(0.0, 0.0, distance)
        );
    }

    view3D.camera.changed.addEventListener(_doSync);
    view3D.camera.percentageChanged = 0.01;

    view2D.scene.screenSpaceCameraController.enableRotate = false;
    view2D.scene.screenSpaceCameraController.enableTranslate = false;
    view2D.scene.screenSpaceCameraController.enableZoom = false;
    view2D.scene.screenSpaceCameraController.enableTilt = false;
    view2D.scene.screenSpaceCameraController.enableLook = false;
}


interface MapViewerCreateOptions {
    container: HTMLElement;
    sceneMode: SceneMode;
    isDebug?: boolean;
    enableGeoNav?: boolean;
    onMapInit?: (viewer: Viewer, sceneMode: SceneMode) => void;
}

/**
 * Cesium.Viewer封装类
 */
class MapViewer { 
    viewer: Viewer | undefined;
    cursorAnimation: any | undefined;
    geoNavWidget: any | undefined;

    constructor(options: MapViewerCreateOptions) {
        const {
            container,
            sceneMode,
            isDebug = false,
            enableGeoNav = true,
            onMapInit
        } = options;

        if (sceneMode === SceneMode.SCENE2D) {
            this.viewer = init2DViewer(container);
            onMapInit?.(this.viewer, SceneMode.SCENE2D);
        } else if (sceneMode === SceneMode.COLUMBUS_VIEW) {
            this.viewer = init2HalfDViewer(container);
            onMapInit?.(this.viewer, SceneMode.COLUMBUS_VIEW);
        } else {
            this.viewer = init3DViewer(container, {
                debug: isDebug,
            });
            if (this.viewer) {
                onMapInit?.(this.viewer, SceneMode.SCENE3D);
            }
        }

        if (this.viewer) {
            if (enableGeoNav) {
                this.viewer.extend(viewerCesiumGeoNavMixin as any);
                this.geoNavWidget = this.viewer.geoNavWidget;
            }
            this.cursorAnimation = new CursorAnimation(this.viewer);
        }
    }

    destroy() {
        if (this.geoNavWidget) {
            this.geoNavWidget.destroy();
            this.geoNavWidget = undefined;
        }
        if (this.cursorAnimation) {
            this.cursorAnimation.destroy();
            this.cursorAnimation = undefined;
        }
        if (this.viewer) {
            this.viewer.destroy();
        }
        this.viewer = undefined;
    }

    public saveSceneAsImage(options?: ExportSceneOptions) {
        if (!this.viewer) return;
        exportSceneAsCanvas(this.viewer, options);
    }
}

export default MapViewer;