package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.mapper.WmsServiceMapper;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.vo.PaddyConditionCatalogVO;
import com.smartrice.gis.models.vo.PaddyConditionProductVO;
import com.smartrice.gis.service.PaddyConditionProductRegistryService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PaddyConditionProductRegistryServiceTest {
    private WmsServiceMapper mapper;
    private PaddyConditionProductRegistryService service;

    @BeforeEach
    void setUp() throws Exception {
        mapper = mock(WmsServiceMapper.class);
        service = new PaddyConditionProductRegistryService();
        inject(service, "wmsServiceMapper", mapper);
        inject(service, "objectMapper", new ObjectMapper());
    }

    @Test
    void catalogsAreYearSpecificAndTotalContractIsSixteen() {
        when(mapper.selectList(any())).thenReturn(List.of());

        PaddyConditionCatalogVO catalog2024 = service.getCatalog(2024);
        PaddyConditionCatalogVO catalog2025 = service.getCatalog(2025);
        PaddyConditionCatalogVO catalog2026 = service.getCatalog(2026);

        assertEquals(6, catalog2024.getExpectedProductCount());
        assertEquals(6, catalog2024.getProducts().size());
        assertEquals(4, catalog2025.getExpectedProductCount());
        assertEquals(4, catalog2025.getProducts().size());
        assertEquals(6, catalog2026.getExpectedProductCount());
        assertEquals(6, catalog2026.getProducts().size());
        assertEquals(List.of(2024, 2025, 2026), service.listSupportedYears());
        assertEquals(16, catalog2024.getExpectedProductCount()
                + catalog2025.getExpectedProductCount()
                + catalog2026.getExpectedProductCount());
    }

    @Test
    void catalog2025ContainsOnlyConfirmedProductsAndExcludesRiceDistribution() {
        when(mapper.selectList(any())).thenReturn(List.of());
        List<PaddyConditionProductVO> products = service.getCatalog(2025).getProducts();
        Set<String> keys = products.stream().map(PaddyConditionProductVO::getSemanticKey).collect(Collectors.toSet());

        assertEquals(Set.of("grainProteinContent", "yield", "tilleringLai", "tilleringLna"), keys);
        assertFalse(keys.contains("riceDistribution"));
        assertTrue(products.stream().allMatch(product -> "SOURCE_DATA_REQUIRED".equals(product.getStatus())));
        assertEquals("%", product(products, "grainProteinContent").getUnit());
        assertEquals("公斤/亩", product(products, "yield").getUnit());
        assertEquals("m²/m²", product(products, "tilleringLai").getUnit());
        assertEquals("TILLERING", product(products, "tilleringLna").getGrowthStage());
    }

    @Test
    void catalog2026UsesOnlyManifestSemanticNames() {
        when(mapper.selectList(any())).thenReturn(List.of());
        Set<String> manifestKeys = service.getCatalog(2026).getProducts().stream()
                .map(PaddyConditionProductVO::getSemanticKey)
                .collect(Collectors.toSet());
        assertEquals(Set.of("bootingLai", "bootingLna", "grainProteinContent",
                "jointingLai", "jointingLna", "yield"), manifestKeys);

        when(mapper.selectList(any())).thenReturn(List.of(verifiedRow(2026, "schoolConfirmed2026", "学校确认专题")));
        List<PaddyConditionProductVO> products = service.getCatalog(2026).getProducts();
        assertEquals(6, products.size());
        assertFalse(products.stream().anyMatch(product -> "schoolConfirmed2026".equals(product.getSemanticKey())));
    }

    @Test
    void completeVerified2024ProductIsAvailable() {
        when(mapper.selectList(any())).thenReturn(List.of(verifiedRow(2024, "yield", null)));
        PaddyConditionProductVO product = service.getCatalog(2024).getProducts().get(0);
        assertEquals(2024, product.getYear());
        assertEquals("yield", product.getSemanticKey());
        assertTrue(product.getAvailable());
        assertEquals("paddy_condition", product.getWms().getWorkspace());
    }

    @Test
    void verifiedRasterDoesNotRequireAcquisitionDates() throws Exception {
        TbWmsService row = verifiedRow(2026, "grainProteinContent", "灌浆期籽粒蛋白质含量");
        var metadata = (com.fasterxml.jackson.databind.node.ObjectNode) new ObjectMapper().readTree(row.getOtherParams());
        metadata.remove(List.of("acquisitionStart", "acquisitionEnd"));
        metadata.put("growthStage", "FILLING");
        row.setOtherParams(metadata.toString());
        when(mapper.selectList(any())).thenReturn(List.of(row));
        PaddyConditionProductVO product = product(service.getCatalog(2026).getProducts(), "grainProteinContent");
        assertTrue(product.getAvailable());
        assertEquals("FILLING", product.getGrowthStage());
        assertEquals(null, product.getAcquisitionStart());
        assertEquals(null, product.getAcquisitionEnd());
    }

    @Test
    void duplicateBusinessKeyFailsClosed() {
        when(mapper.selectList(any())).thenReturn(List.of(
                verifiedRow(2024, "yield", null), verifiedRow(2024, "yield", null)));
        assertFalse(service.getCatalog(2024).getProducts().get(0).getAvailable());
    }

    @Test
    void incompleteProvenanceFailsClosed() {
        TbWmsService row = verifiedRow(2024, "yield", null);
        row.setOtherParams(row.getOtherParams().replace(
                "\"checksumSha256\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",", ""));
        when(mapper.selectList(any())).thenReturn(List.of(row));
        assertFalse(service.getCatalog(2024).getProducts().get(0).getAvailable());
    }

    @Test
    void unsupportedYearIsRejected() {
        assertThrows(IllegalArgumentException.class, () -> service.getCatalog(2023));
    }

    @Test
    void previewDeliveryUrlsUseConfiguredDataPlaneAndContentHashes() throws Exception {
        inject(service, "assetBasePath", "/secured-paddy-assets/");
        inject(service, "assetBucket", "qa-paddy-assets");
        when(mapper.selectList(any())).thenReturn(List.of());

        PaddyConditionProductVO product = product(service.getCatalog(2024).getProducts(), "yield");
        var preview = product.getPreview();

        assertTrue(preview.getDisplayPreviewUrl().startsWith("/secured-paddy-assets/qa-paddy-assets/"));
        assertTrue(preview.getDisplayPreviewUrl().endsWith("/" + preview.getContentHash() + ".jpg"));
        assertTrue(preview.getOriginalAssetUrl().startsWith("/secured-paddy-assets/qa-paddy-assets/"));
        assertTrue(preview.getOriginalAssetUrl().endsWith("/" + preview.getChecksumSha256() + ".jpg"));
        assertFalse(preview.getDisplayPreviewUrl().contains("E:"));
        assertFalse(preview.getOriginalAssetUrl().contains("E:"));
    }

    @Test
    void allSixteenStructuredLegendsRoundTripFromTheAuditedManifest() throws Exception {
        ObjectMapper json = new ObjectMapper();
        var assets = json.readTree(java.nio.file.Files.readString(
                java.nio.file.Path.of("..", "..", "deploy", "paddy", "manifest.json"))).path("assets");
        assertEquals(16, assets.size());
        for (var asset : assets) {
            int year = asset.path("year").asInt();
            String key = asset.path("semanticKey").asText();
            TbWmsService row = verifiedRow(year, key, asset.path("displayLabel").asText());
            var metadata = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(row.getOtherParams());
            metadata.putObject("legend").put("legend_title", "database value must not override manifest");
            metadata.put("unit", asset.path("unit").asText());
            row.setOtherParams(metadata.toString());
            when(mapper.selectList(any())).thenReturn(List.of(row));
            var catalogProduct = product(service.getCatalog(year).getProducts(), key);
            assertEquals(asset.path("displayLabel").asText(), catalogProduct.getDisplayLabel());
            assertEquals(asset.path("unit").asText(), catalogProduct.getUnit());
            var legend = catalogProduct.getLegend();
            assertEquals(catalogProduct.getDisplayLabel(), legend.getLegendTitle());
            assertEquals(catalogProduct.getUnit(), legend.getLegendUnit());
            assertTrue(legend.getAvailable(), year + "/" + key);
            var serialized = json.valueToTree(legend);
            for (String field : List.of("semantic_key", "year", "applicable_years", "legend_title",
                    "legend_unit", "classification_type", "breaks", "labels", "colors", "legend_classes",
                    "nodata_color", "nodata_label", "nodata_rendering", "source", "source_version")) {
                assertEquals(asset.path("legend").path(field), serialized.path(field), field);
            }
            assertEquals(4, legend.getLegendClasses().size());
        }
    }

    @Test
    void databaseLegendCannotOverrideBundledAuthorityAndMissingProductStillHasPreviewLegend() throws Exception {
        ObjectMapper json = new ObjectMapper();
        var fixture = json.readTree(java.nio.file.Files.readString(
                java.nio.file.Path.of("..", "..", "deploy", "paddy", "manifest.json")))
                .path("assets").get(0).path("legend");
        for (String fault : List.of("missing", "count", "order", "color", "operator", "range", "title", "nodata", "precision")) {
            TbWmsService row = verifiedRow(2024, "yield", null);
            var metadata = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(row.getOtherParams());
            var legend = (com.fasterxml.jackson.databind.node.ObjectNode) fixture.deepCopy();
            var classes = (com.fasterxml.jackson.databind.node.ArrayNode) legend.path("legend_classes");
            var second = (com.fasterxml.jackson.databind.node.ObjectNode) classes.get(1);
            switch (fault) {
                case "count" -> classes.remove(0);
                case "order" -> second.put("order", 1);
                case "color" -> second.put("color", "url(bad)");
                case "operator" -> second.put("operator", "UNKNOWN");
                case "range" -> second.put("min", 0);
                case "title" -> legend.remove("legend_title");
                case "nodata" -> second.put("label", "NoData");
                case "precision" -> second.put("label", "525.0000 - 600");
                default -> { }
            }
            if (!fault.equals("missing")) metadata.set("legend", legend);
            row.setOtherParams(metadata.toString());
            when(mapper.selectList(any())).thenReturn(List.of(row));
            var product = service.getCatalog(2024).getProducts().get(0);
            assertTrue(product.getAvailable());
            assertTrue(product.getLegend().getAvailable(), fault);
            assertEquals(fixture.path("legend_classes"), product.getLegend().getLegendClasses(), fault);
        }

        when(mapper.selectList(any())).thenReturn(List.of());
        var unavailable = service.getCatalog(2024).getProducts().get(0);
        assertFalse(unavailable.getAvailable());
        assertTrue(unavailable.getLegend().getAvailable());
        assertEquals("AUTHORITATIVE_JPG", unavailable.getLegend().getSource());
    }

    private static PaddyConditionProductVO product(List<PaddyConditionProductVO> products, String semanticKey) {
        return products.stream()
                .filter(product -> semanticKey.equals(product.getSemanticKey()))
                .findFirst()
                .orElseThrow();
    }

    private TbWmsService verifiedRow(int year, String semanticKey, String displayLabel) {
        TbWmsService row = new TbWmsService();
        row.setStatus(1);
        row.setNodeType(2);
        row.setScopeStatus("VALID");
        row.setGeoserverWorkspace("paddy_condition");
        row.setGeoserverLayerName("paddy_" + year + "_" + semanticKey);
        row.setStyleName("paddy_" + semanticKey);
        row.setOtherParams("{\"contract\":\"FULL_AREA_PADDY_CONDITION_V1\",\"status\":\"ACTIVE_VERIFIED\","
                + "\"year\":" + year + ",\"semanticKey\":\"" + semanticKey + "\","
                + (displayLabel == null ? "" : "\"displayLabel\":\"" + displayLabel + "\",")
                + "\"sourceProvenance\":\"owner supplied\",\"acquisitionStart\":\"" + year + "-01-01\","
                + "\"acquisitionEnd\":\"" + year + "-12-31\",\"productOriginType\":\"authoritative raster\","
                + "\"unit\":\"t/ha\",\"crs\":\"EPSG:4326\",\"bbox\":\"120,30,122,32\","
                + "\"checksumSha256\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\","
                + "\"generationMethod\":\"school product\",\"sourceDescription\":\"verified product\","
                + "\"intendedArea\":\"Shanghai rice area\"}");
        return row;
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }
}
