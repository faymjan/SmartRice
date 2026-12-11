package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PaddyConditionFrontendContractTest {
    @Test
    void frontendLoadsOneYearAtATimeAndPendingProductsNeverRequestWms() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String api = read("api/paddy-condition.ts");

        assertTrue(page.contains("const years = ref<number[]>([])"));
        assertTrue(page.contains("getPaddyConditionYears()"));
        assertTrue(page.contains("getPaddyConditionCatalog(year, controller.signal)"));
        assertTrue(page.contains("源栅格接入前不会请求 WMS"));
        assertTrue(page.contains("if (!product?.available || !product.wms?.workspace || !product.wms.layerName)"));
        assertTrue(api.contains("/business/paddy-condition/catalog"));
        assertTrue(api.contains("params: { year }"));
        assertFalse(page.contains("2025_"));
        assertFalse(page.contains("2026_"));
        assertFalse(page.contains("const years = ["));
        assertFalse(page.contains("selectedYear === 2024"));
        assertFalse(page.contains("selectedYear === 2025"));
        assertFalse(page.contains("selectedYear === 2026"));
        assertTrue(api.contains("/business/paddy-condition/catalog/years"));
        assertTrue(page.contains("catalog?.expectedProductCount"));
    }

    @Test
    void navigationHasOneHeaderTriggerAndNoLeftSidebarEntry() throws Exception {
        String router = read("router/index.ts");
        String header = read("Layout/screen-layout/ScreenHeader.vue");
        String layout = read("Layout/screen-layout/index.vue");

        assertTrue(router.contains("screen/full-area-paddy-condition"));
        assertTrue(router.contains("screenChildMeta('全域稻情')"));
        assertEquals(1, occurrences(header, ">全域稻情</span>"));
        assertTrue(header.contains("data-testid=\"full-area-paddy-header-trigger\""));
        assertTrue(header.contains(":aria-expanded=\"isFullAreaPaddyPanelOpen\""));
        assertTrue(header.contains("class=\"dock-item header-nav-item paddy-header-trigger\""));
        assertTrue(header.contains("class=\"dock-label header-nav-label\">全域稻情</span>"));
        assertTrue(header.contains("<DataLine />"));
        int leftWing = header.indexOf("data-testid=\"header-left-wing\"");
        int trigger = header.indexOf("data-testid=\"full-area-paddy-header-trigger\"");
        int centerTitle = header.indexOf("data-testid=\"header-center-title-zone\"");
        int rightNav = header.indexOf("data-testid=\"header-right-nav-zone\"");
        int dockContainer = header.indexOf("class=\"dock-container");
        assertTrue(leftWing < trigger && trigger < centerTitle && centerTitle < rightNav);
        assertTrue(trigger < dockContainer);
        assertTrue(header.contains("gap: 40px"));
        assertTrue(header.contains("label: '播栽方案'"));
        assertFalse(header.contains("label: '种植规划'"));
        assertFalse(layout.contains("<ScreenDock"));
        assertFalse(layout.contains("import ScreenDock"));
        assertFalse(Files.exists(Path.of("..", "..", "web", "src", "Layout", "screen-layout", "ScreenDock.vue")));
        assertFalse(Files.exists(Path.of("..", "..", "web", "src", "Layout", "screen-layout", "ScreenDock copy.vue")));
    }

    @Test
    void floatingPanelSupportsEveryCollapsePathWithoutLayoutShift() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String header = read("Layout/screen-layout/ScreenHeader.vue");

        assertTrue(page.contains("v-if=\"isFullAreaPaddyPanelOpen\""));
        assertTrue(page.contains("data-testid=\"paddy-panel-collapse\""));
        assertTrue(page.contains("<ArrowLeftBold />"));
        assertFalse(page.contains("handleOutsidePointerDown"));
        assertFalse(page.contains("syncPanelAnchor"));
        assertFalse(page.contains("panelLeft"));
        assertTrue(page.contains("event.key !== 'Escape'"));
        assertTrue(page.contains("position: absolute"));
        assertTrue(page.contains("top: 12px"));
        assertTrue(page.contains("left: 12px"));
        assertTrue(page.contains("width: min(400px, calc(100% - 24px))"));
        assertTrue(page.contains("top: 8px; left: 8px"));
        assertTrue(page.contains("overflow-y: auto"));
        assertTrue(page.contains("transform: translateX(-100%)"));
        assertTrue(header.contains("toggleFullAreaPaddyPanel()"));
        assertTrue(header.contains(".header-nav-item"));
        assertTrue(header.contains(".header-nav-label"));
        assertTrue(header.contains("&.is-active"));
        assertFalse(header.contains(".paddy-header-trigger:hover"));
        assertTrue(page.contains("@media (max-width: 768px)"));
        assertTrue(page.contains("@media (max-width: 420px)"));
        assertTrue(header.contains("grid-template-areas:"));
        assertTrue(header.contains("'paddy nav'"));
    }

    @Test
    void activeWmsUsesRegisteredStyleAndCatalogBboxWithoutLegendGraphicProbe() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String manager = read("hooks/useWmsLayerManagerHook.ts");
        String events = read("utils/event-bus.ts");

        assertFalse(page.contains("GetLegendGraphic"));
        assertFalse(page.contains("decodeLegendImage"));
        assertTrue(page.contains("<PaddyLegend"));
        assertTrue(page.contains("styleName: product.wms.styleName"));
        assertTrue(page.contains("bbox"));
        assertTrue(page.contains("parseWmsBbox(product.wms.bbox)"));
        assertTrue(events.contains("bbox?: readonly [number, number, number, number]"));
        assertTrue(manager.contains("STYLES: styleName"));
        assertTrue(manager.contains("const coverageRectangle = Rectangle.fromDegrees"));
        assertTrue(manager.contains("new GeographicTilingScheme"));
        assertTrue(manager.contains("rectangle: coverageRectangle"));
        assertTrue(manager.contains("tilingScheme: coverageTilingScheme"));
        assertTrue(manager.contains("numberOfLevelZeroTilesX: 1"));
        assertTrue(manager.contains("numberOfLevelZeroTilesY: 1"));
        assertTrue(manager.contains("selectionKey === activeSelectionKey"));
        assertTrue(manager.contains("bbox.every(Number.isFinite)"));
        assertFalse(manager.contains("Rectangle.fromDegrees(120"));
    }

    @Test
    void staleCatalogRequestsAreAbortedAndCannotCrossYears() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String api = read("api/paddy-condition.ts");
        assertTrue(page.contains("catalogAbortController?.abort()"));
        assertTrue(page.contains("new AbortController()"));
        assertTrue(page.contains("getPaddyConditionCatalog(year, controller.signal)"));
        assertTrue(page.contains("version !== catalogRequestVersion"));
        assertTrue(api.contains("signal?: AbortSignal"));
        assertTrue(api.contains("signal"));
    }

    @Test
    void digitalPaddyOwnsNoLegacyLegendDomStateOrEvents() throws Exception {
        String page = read("views/Screen/digital-paddy/index.vue");
        for (String token : new String[] {"Legend", "legend-", "指标类型", "leftLegendExpanded"}) {
            assertFalse(page.contains(token), token);
        }
        for (String file : new String[] {"IndicatorLegendPanel.vue", "useDigitalPaddyLegend.ts"}) {
            assertFalse(Files.exists(Path.of("..", "..", "web", "src", "views", "Screen", "digital-paddy", file)));
        }
        assertTrue(page.contains("<FieldInfoPanel"));
        assertTrue(page.contains("<cesium-map-tools"));
        String map = read("Layout/screen-layout/ScreenMainContent.vue");
        String events = read("utils/event-bus.ts");
        assertFalse(map.contains("switchIndicatorWmsLayerByName"));
        assertFalse(map.contains("business/farms/map/wms"));
        assertFalse(events.contains("DIGITAL_PADDY_INDICATOR_LAYER_CHANGE"));
        assertTrue(events.contains("PADDY_CONDITION_LAYER_CHANGE"));
    }

    @Test
    void panelOwnsOneStructuredLegendAndNoThirdMetadataCardOrToggle() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String legend = read("views/Screen/full-area-paddy-condition/PaddyLegend.vue");
        for (String token : new String[] {"专题信息", "product-detail", "growthStageLabel", "sourceLabel", "<dl>"}) {
            assertFalse(page.contains(token), token);
        }
        assertEquals(1, occurrences(page, "<PaddyLegend"));
        assertTrue(page.contains(":legend=\"selectedProduct?.legend\""));
        assertTrue(legend.contains("<ScreenSidePanelShell"));
        assertTrue(legend.contains("classes.length === 4"));
        assertTrue(legend.contains("legend.legend_title"));
        assertTrue(legend.contains("legend.legend_unit"));
        assertTrue(legend.contains("backgroundColor: item.color"));
        assertTrue(legend.contains("border-radius: 0"));
        assertTrue(legend.contains("{{ item.label }}"));
        assertTrue(legend.contains("paddy-legend-nodata"));
        assertTrue(legend.contains("legend.nodata_label"));
        assertTrue(legend.contains("width: 48px; height: 22px"));
        assertTrue(legend.contains("font-size: 14px; font-variant-numeric: tabular-nums"));
        for (String token : new String[] {"<img", "<el-select", "<el-empty", "ScreenCollapsiblePanel", "EventBus"}) {
            assertFalse(legend.contains(token), token);
        }
    }

    @Test
    void everyYearConsumesPreviewMetadataWithoutFilenameOrYearFallbacks() throws Exception {
        String page = read("views/Screen/full-area-paddy-condition/index.vue");
        String api = read("api/paddy-condition.ts");
        String preview = read("views/Screen/full-area-paddy-condition/PaddyThematicPreview.vue");
        String loader = read("views/Screen/full-area-paddy-condition/paddy-preview-loader.ts");
        String legend = read("views/Screen/full-area-paddy-condition/PaddyLegend.vue");
        String uiCopy = read("views/Screen/full-area-paddy-condition/paddy-ui-copy.ts");

        assertTrue(page.contains("<PaddyThematicPreview"));
        assertTrue(page.contains("const preview = product?.preview"));
        assertTrue(page.contains("preview.sourceYear !== product.year"));
        assertTrue(page.contains("src: preview.displayPreviewUrl"));
        assertTrue(page.contains("filename: preview.displayFilename"));
        assertTrue(page.contains("downloadSrc: preview.originalAssetUrl"));
        assertFalse(page.contains("imageBySemanticKey"));
        assertFalse(page.contains("/paddy-condition/2026/"));
        assertTrue(api.contains("preview?: PaddyConditionPreviewMetadata | null"));
        assertTrue(api.contains("sourceType: 'AUTHORITATIVE_JPG'"));
        assertTrue(page.contains("if (thematicPreviewOpen.value)"));
        assertTrue(preview.contains("<Teleport to=\"body\">"));
        assertTrue(preview.contains("data-testid=\"paddy-thematic-modal\""));
        assertTrue(preview.contains("@click=\"downloadOriginal\""));
        assertTrue(preview.contains("downloadPaddyOriginal(current.downloadSrc, current.downloadFilename)"));
        assertTrue(preview.contains("@click.self=\"emit('update:open', false)\""));
        assertTrue(preview.contains("@media (max-width: 520px)"));
        assertTrue(preview.contains("max-height: calc(100vh - 150px)"));
        assertTrue(preview.contains("paddy-preview-safe-crop"));
        assertTrue(preview.contains("paddy-expanded-safe-crop"));
        assertTrue(preview.contains(":viewBox=\"cropViewBox\""));
        assertFalse(preview.contains("<img :src=\"image.src\""));
        assertTrue(api.contains("safeCropRect"));
        assertTrue(preview.contains("displayWidth"));
        assertTrue(preview.contains("displayHeight"));
        assertFalse(preview.contains("object-fit: cover"));
        assertTrue(preview.contains("const loaded = await loadDecodedPaddyPreview(requestedImage.src)"));
        assertTrue(preview.contains("version !== imageRequestVersion"));
        assertTrue(preview.contains("displayedImage.value = { ...requestedImage, renderedSrc: loaded.objectUrl }"));
        assertTrue(preview.contains(":href=\"displayedImage.renderedSrc\""));
        assertTrue(preview.contains(":disabled=\"!displayedImage\""));
        assertTrue(preview.contains("v-if=\"open && displayedImage\""));
        assertFalse(preview.contains(":href=\"displayedImage?.src ?? image.src\""));
        assertTrue(page.contains("catalogCache = new Map<number, PaddyConditionCatalog>()"));
        assertTrue(page.contains("selectedYear.value = catalog.value.year"));
        assertTrue(page.contains("suppressNextYearLoad"));
        assertTrue(page.contains("schedulePaddyPreviewPrefetch(urls)"));
        assertFalse(page.contains("catalog.value = null"));
        assertTrue(loader.contains("MAX_PREFETCH_ASSETS = 2"));
        assertTrue(loader.contains("image.decode()"));
        assertTrue(loader.contains("Authorization: `Bearer ${token}`"));
        assertTrue(loader.contains("fetchPaddyAssetBlob(url)"));
        assertTrue(loader.contains("cache: 'force-cache'"));
        assertTrue(loader.contains("URL.createObjectURL(blob)"));
        assertTrue(loader.contains("connection?.saveData"));
        assertTrue(loader.contains("effectiveType === '2g'"));
        assertFalse(loader.contains("originalAssetUrl"));
        assertTrue(legend.contains("PADDY_NODATA_PRODUCT_LABEL"));
        assertTrue(legend.contains("查看无数据区域说明"));
        assertTrue(legend.contains("nodataHelpOpen"));
        assertTrue(legend.contains("<Teleport to=\"body\">"));
        assertTrue(legend.contains("position: fixed"));
        assertTrue(legend.contains("updateNodataHelpPosition"));
        assertTrue(legend.contains("document.addEventListener('pointerdown', handleDocumentPointerDown)"));
        assertTrue(legend.contains("document.addEventListener('keydown', handleDocumentKeydown)"));
        assertTrue(legend.contains("watch(() => props.productKey, () => closeNodataHelp())"));
        assertTrue(legend.contains(":aria-describedby=\"nodataHelpOpen ? 'paddy-nodata-help' : undefined\""));
        assertFalse(legend.contains("position: absolute; z-index: 3"));
        assertTrue(uiCopy.contains("无数据区域"));
        assertTrue(uiCopy.contains("主要为非水稻种植区"));
        assertTrue(uiCopy.contains("不代表数值为 0 或最低等级"));
    }

    private static int occurrences(String value, String token) {
        return (value.length() - value.replace(token, "").length()) / token.length();
    }

    @Test
    void asyncTerrainCompletionCannotWriteToADisposedViewer() throws Exception {
        String code = read("components/ViewerMap/utils.ts").replace("\r\n", "\n");
        assertTrue(code.contains("const terrainProvider = await CesiumTerrainProvider.fromUrl(terrainUrl)"));
        assertTrue(code.contains("if (!isViewerAlive()) return;\n        viewer.terrainProvider = terrainProvider;"));
        assertTrue(code.contains("!viewer.isDestroyed() && viewer.scene"));
        assertTrue(code.contains("void loadOnlineTerrainData(viewer)"));
        assertFalse(code.contains("CesiumTerrainProvider.fromUrl('http://data.marsgis.cn/terrain').then"));
    }

    private static String read(String relative) throws Exception {
        return Files.readString(Path.of("..", "..", "web", "src").resolve(relative).normalize(), StandardCharsets.UTF_8);
    }
}
