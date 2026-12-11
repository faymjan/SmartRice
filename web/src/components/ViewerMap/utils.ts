import { Viewer, ImageryLayer, UrlTemplateImageryProvider, CesiumTerrainProvider, SceneMode, Ion, IonResource } from 'cesium'
// import type { LayerExtent, TileLayerVo } from '@/api/map-server/tile-layer/types'
// import { listTileLayerByAll } from '@/api/map-server/tile-layer'
import { appLogger } from '@/utils/logger';

/**
 * 高德地图瓦片 URL（Web Mercator，GCJ-02 坐标基准）。
 * style 取值：6=卫星影像，7=矢量，8=注记。
 * 高德瓦片无需 key，子域 webst01~webst04。
 */
const buildAmapUrl = (style: string): string =>
  `https://webst0{s}.is.autonavi.com/appmaptile?style=${style}&x={x}&y={y}&z={z}`;

/**
 * 加载底图（高德影像/矢量 + 天地图地形）
 * @param {Viewer} viewer 三维场景对象
 * @param {string} tdtAccessKey 天地图 key（仅地形图 ter 需要，高德无需）
 * @param {string} tdtType 底图类型:img(卫星带地名) / vec(矢量导航) / ter(天地图地形)
 */
export function loadTdtLayers(
    viewer: Viewer,
    tdtAccessKey?: string,
    tdtType?: string
): ImageryLayer[] {
    const isViewerReady = () => {
        try {
            const candidate = viewer as any;
            return Boolean(candidate && !candidate.isDestroyed?.() && candidate.scene && candidate.imageryLayers);
        } catch {
            return false;
        }
    };
    if (!isViewerReady()) return [];

    // 高德：img = 卫星影像(6)+注记(8)，vec = 矢量导航(7)+注记(8)，ter = 纯卫星(6) 配合倾斜视角看3D
    const _styles: string[] = tdtType === 'vec' ? ['7', '8'] : (tdtType === 'ter' ? ['6'] : ['6', '8']);
    return _styles.flatMap((style: string) => {
        if (!isViewerReady()) return [];
        try {
            const layer = viewer.imageryLayers.addImageryProvider(
                new UrlTemplateImageryProvider({
                    url: buildAmapUrl(style),
                    maximumLevel: 18,
                    subdomains: ['1', '2', '3', '4'],
                })
            );
            // 标记为底图图层，供切换时识别移除
            layer.name = `baseMap_${tdtType}_${style}`;
            return [layer];
        } catch (error) {
            // Route teardown may synchronously dispose the Viewer while map
            // initialization is still queued; do not surface a console error.
            return [];
        }
    });
}

/**
 * 加载 3D 地形数据（Cesium World Terrain，全球高精度地形）
 * 需要 Cesium ion token（免费注册 https://ion.cesium.com 获取），
 * 配置到环境变量 VITE_CESIUM_ION_TOKEN。
 * @param viewer 三维场景对象
 */
export const loadOnlineTerrainData = async (viewer: Viewer, _terrainUrl?: string) => {
    const isViewerAlive = () => {
        try { return Boolean(viewer && !viewer.isDestroyed() && viewer.scene); }
        catch { return false; }
    };
    if (!isViewerAlive()) return;
    const token = import.meta.env.VITE_CESIUM_ION_TOKEN;
    if (!token) {
        appLogger.warn('VITE_CESIUM_ION_TOKEN 未配置，3D 地形不可用');
        return;
    }
    try {
        Ion.defaultAccessToken = token;
        const terrainProvider = await CesiumTerrainProvider.fromUrl(
            IonResource.fromAssetId(1),
            { requestVertexNormals: true, requestWaterMask: true }
        );
        // A route change/logout can destroy the viewer while the request is in flight.
        if (!isViewerAlive()) return;
        viewer.terrainProvider = terrainProvider;
        // 注意：不启用 globe.enableLighting，否则地球被光照渲染整体变暗，
        // 导致卫星底图发暗、进场动画发暗、倾斜视角下地形图漆黑。
    } catch (e) {
        if (isViewerAlive()) appLogger.warn('加载 3D 地形失败::', e);
    }
}


/**
 * 加载互联网在线地图资源
 * @param viewer 三维场景对象
 * @param sceneMode 模式
 */
export const _loadOnlineMapData = async (viewer: Viewer, sceneMode: SceneMode) => {
    //>>1.0 加载基础地图
    const _layers: ImageryLayer[] = loadTdtLayers(viewer, import.meta.env.VITE_TDT_ACCESS_KEY, 'img');
    appLogger.debug('_layers::', _layers);

    //>>2.0 如果是三维模式,需要加载地形数据
    if (sceneMode === SceneMode.SCENE3D) {
        // Non-blocking startup; the loader owns rejection and teardown handling.
        void loadOnlineTerrainData(viewer);
    }
}

/**
 * 加载离线地图资源
 * @param viewer 三维场景对象
 * @param sceneMode 模式
 */
// export const _loadOfflineMapData = async (viewer: Viewer, sceneMode: SceneMode) => {
//     //>>1.0 加载基础地图

//     //生产环境
//     //根据epsg编码获取tilingScheme实例
//     function getTileScheme(epsg: string) {
//         switch (epsg) {
//             case 'EPSG:4326':
//                 return new GeographicTilingScheme();
//             case 'EPSG:3857':
//                 return new WebMercatorTilingScheme();
//             default:
//                 return new WebMercatorTilingScheme();
//         }
//     }


//     //请求图层列表
//     listTileLayerByAll().then((res) => (res?.data || []) as TileLayerVo[]).then(async (tileLayerList: TileLayerVo[]) => {
//         //1. 判断是否为空
//         if (isEmpty(tileLayerList)) {
//             return;
//         }
//         //2.根据LayerOrder排序
//         const _sortedTileLayerList = tileLayerList.sort((a: TileLayerVo, b: TileLayerVo) => a.layerOrder - b.layerOrder);
//         //3. 遍历排序之后的图层
//         for (let i = 0, len = _sortedTileLayerList.length; i < len; i++) {
//             const _tileLayer: TileLayerVo = _sortedTileLayerList[i];
//             //解析参数
//             const extent = _tileLayer.extent || {
//                 "west": -180.0,
//                 "east": 180.0,
//                 "south": -85.051129,
//                 "north": 85.051129
//             } as LayerExtent;
//             console.log('extent::', extent);
//             const visible = !!_tileLayer.isVisible;
//             const flyTo = _tileLayer.flyTo || false;
//             console.log('visible::', visible, 'flyTo::', flyTo);
//             const rectangle = Rectangle.fromDegrees(extent.west, extent.south, extent.east, extent.north);
//             const imageryLayer = new ImageryLayer(new UrlTemplateImageryProvider({
//                 url: _tileLayer.url,
//                 minimumLevel: _tileLayer.minLevel,
//                 maximumLevel: _tileLayer.maxLevel,
//                 rectangle: rectangle,
//                 tilingScheme: getTileScheme(_tileLayer.projection),
//             }), {
//                 show: visible,
//             });
//             viewer.imageryLayers.add(imageryLayer, (imageryLayer as any)?.index);
//             if (visible && flyTo) {
//                 viewer.camera.setView({
//                     destination: Rectangle.fromDegrees(extent.west, extent.south, extent.east, extent.north),
//                 });
//                 // viewer.camera.flyTo({
//                 //   destination: rectangle,
//                 // })
//             }
//         }
//     })

//     //>>2.0 如果是三维模式,需要加载地形数据
//     // if (sceneMode === SceneMode.SCENE3D) {
//     //     //获取默认地形图层
//     //     getDefaultTerrainLayer().then(res => res.data || {}).then(async (terrainLayer: TerrainLayerVo) => {
//     //         console.log('getDefaultTerrainLayer::', terrainLayer);
//     //         if (isEmpty(terrainLayer)) {
//     //             return;
//     //         }
//     //         //加载地形数据
//     //         try {
//     //             viewer.terrainProvider = await CesiumTerrainProvider.fromUrl(terrainLayer.url)
//     //         } catch (err) {
//     //             console.log('地形服务数据加载失败::', err);
//     //         }
//     //     })
//     // }
// }



/**
 * 初始化地图场景数据
 */
export const loadMapDataForViewer = async (viewer: Viewer, sceneMode: SceneMode) => {
    let isOnline: string = (window as any)?.appConfig?.isOnlineMap || true;
    appLogger.debug('(window as any).appConfig.isOnlineMap::', isOnline)
    appLogger.debug('flag::', isOnline);
    if (isOnline) {
        appLogger.debug('加载在线地图数据...')
        await _loadOnlineMapData(viewer, sceneMode);
    } else {
        appLogger.debug('加载离线地图数据...')
        appLogger.warn('离线地图配置尚未启用，跳过基础图层加载');
    }
}
