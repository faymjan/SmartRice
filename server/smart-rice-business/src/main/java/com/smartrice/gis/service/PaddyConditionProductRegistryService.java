package com.smartrice.gis.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.mapper.WmsServiceMapper;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.vo.PaddyConditionCatalogVO;
import com.smartrice.gis.models.vo.PaddyConditionLegendMetadataVO;
import com.smartrice.gis.models.vo.PaddyConditionPreviewCropRectVO;
import com.smartrice.gis.models.vo.PaddyConditionPreviewDisplayMetadataVO;
import com.smartrice.gis.models.vo.PaddyConditionPreviewMetadataVO;
import com.smartrice.gis.models.vo.PaddyConditionProductVO;
import com.smartrice.gis.models.vo.PaddyConditionWmsMetadataVO;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Full-area paddy-condition catalog backed by audited asset manifests.
 */
@Service
public class PaddyConditionProductRegistryService {
    public static final String CONTRACT = "FULL_AREA_PADDY_CONDITION_V1";
    public static final String PRODUCT_CONTRACT = "SMART_RICE_PADDY_PRODUCTION_ASSETS_V1";
    public static final String PREVIEW_CONTRACT = "FULL_AREA_PADDY_CONDITION_PREVIEW_V1";
    public static final String PREVIEW_DISPLAY_CONTRACT = "PREVIEW_DISPLAY_CONTRACT_V1";
    public static final String ACTIVE_VERIFIED = "ACTIVE_VERIFIED";
    public static final String SOURCE_RASTER_PENDING = "SOURCE_RASTER_PENDING";
    public static final String SOURCE_DATA_REQUIRED = "SOURCE_DATA_REQUIRED";

    @Resource private WmsServiceMapper wmsServiceMapper;
    @Resource private ObjectMapper objectMapper;
    @Value("${SMART_RICE_PADDY_ASSET_BASE_PATH:/paddy-assets}")
    private String assetBasePath = "/paddy-assets";
    @Value("${SMART_RICE_PADDY_ASSET_BUCKET:${rust-fs.client.bucket-name:smart-rice-images}}")
    private String assetBucket = "smart-rice-images";
    private volatile CatalogContract catalogContract;
    private volatile Map<String, PaddyConditionPreviewMetadataVO> previewAssets;

    public PaddyConditionCatalogVO getCatalog(int year) {
        assertSupportedYear(year);
        return buildCatalog(year, loadRegistryRows());
    }

    public List<Integer> listSupportedYears() {
        return catalogContract().years();
    }

    public Set<String> listAvailableLayerNames() {
        List<TbWmsService> rows = loadRegistryRows();
        Set<String> names = new LinkedHashSet<>();
        for (Integer year : listSupportedYears()) {
            for (PaddyConditionProductVO product : buildCatalog(year, rows).getProducts()) {
                PaddyConditionWmsMetadataVO wms = product.getWms();
                if (!Boolean.TRUE.equals(product.getAvailable()) || wms == null) continue;
                names.add(wms.getLayerName());
                names.add(wms.getWorkspace() + ":" + wms.getLayerName());
            }
        }
        return names;
    }

    private PaddyConditionCatalogVO buildCatalog(int year, List<TbWmsService> rows) {
        CatalogContract contract = catalogContract();
        List<ProductDefinition> definitions = contract.productsByYear().get(year);
        Map<String, PaddyConditionProductVO> registered = new LinkedHashMap<>();
        Set<String> ambiguous = new LinkedHashSet<>();

        for (TbWmsService row : rows) {
            PaddyConditionProductVO product = parseRegistered(row, year, definitions);
            if (product == null) continue;
            String semanticKey = product.getSemanticKey();
            if (registered.containsKey(semanticKey)) {
                registered.remove(semanticKey);
                ambiguous.add(semanticKey);
            } else if (!ambiguous.contains(semanticKey)) {
                registered.put(semanticKey, product);
            }
        }

        List<PaddyConditionProductVO> products = new ArrayList<>();
        for (ProductDefinition definition : definitions) {
            PaddyConditionProductVO product = registered.get(definition.semanticKey());
            products.add(withPreview(product != null ? product : unavailable(year, definition)));
        }
        return new PaddyConditionCatalogVO(year, contract.expectedCounts().get(year), products);
    }

    private List<TbWmsService> loadRegistryRows() {
        return wmsServiceMapper.selectList(
                new LambdaQueryWrapper<TbWmsService>()
                        .isNull(TbWmsService::getFarmId)
                        .eq(TbWmsService::getScopeStatus, "VALID")
                        .eq(TbWmsService::getNodeType, 2));
    }

    private PaddyConditionProductVO parseRegistered(
            TbWmsService row,
            int requestedYear,
            List<ProductDefinition> definitions) {
        if (row.getStatus() == null || row.getStatus() != 1 || !StringUtils.hasText(row.getOtherParams())) return null;
        try {
            JsonNode metadata = objectMapper.readTree(row.getOtherParams());
            if (!CONTRACT.equals(text(metadata, "contract")) || metadata.path("year").asInt(0) != requestedYear) return null;

            String semanticKey = firstText(metadata, "semanticKey", "indicatorKey");
            ProductDefinition definition = findDefinition(definitions, semanticKey);
            if (definition == null) return null;

            String metadataLabel = firstText(metadata, "displayLabel", "indicatorLabel");
            String displayLabel = definition != null ? definition.displayLabel() : metadataLabel;
            if (!StringUtils.hasText(semanticKey) || !StringUtils.hasText(displayLabel)) return null;

            String status = text(metadata, "status");
            String unit = firstPresent(text(metadata, "unit"), definition == null ? null : definition.unit());
            String growthStage = firstPresent(text(metadata, "growthStage"), definition == null ? null : definition.growthStage());
            String source = firstText(metadata, "source", "sourceProvenance");
            String legacyDate = text(metadata, "acquisitionOrProductionDate");
            String acquisitionStart = firstPresent(text(metadata, "acquisitionStart"), legacyDate);
            String acquisitionEnd = firstPresent(text(metadata, "acquisitionEnd"), legacyDate);

            if (SOURCE_RASTER_PENDING.equals(status)) {
                return new PaddyConditionProductVO(requestedYear, semanticKey, displayLabel, unit, growthStage,
                        SOURCE_RASTER_PENDING, false, source, acquisitionStart, acquisitionEnd, null,
                        parseLegend(definition.legend(), null), null);
            }
            if (!ACTIVE_VERIFIED.equals(status)) return null;

            String provenance = text(metadata, "sourceProvenance");
            String originType = text(metadata, "productOriginType");
            String crs = text(metadata, "crs");
            String bbox = text(metadata, "bbox");
            String checksum = text(metadata, "checksumSha256");
            String generationMethod = text(metadata, "generationMethod");
            String sourceDescription = text(metadata, "sourceDescription");
            String intendedArea = text(metadata, "intendedArea");
            if (!allPresent(row.getGeoserverWorkspace(), row.getGeoserverLayerName(), provenance,
                    originType, unit, crs, bbox, checksum,
                    generationMethod, sourceDescription, intendedArea)
                    || !checksum.matches("(?i)^[a-f0-9]{64}$")) return null;

            String styleName = trim(row.getStyleName());
            PaddyConditionWmsMetadataVO wms = new PaddyConditionWmsMetadataVO(
                    row.getGeoserverWorkspace().trim(), row.getGeoserverLayerName().trim(), styleName,
                    crs, bbox, checksum.toLowerCase());
            return new PaddyConditionProductVO(requestedYear, semanticKey, displayLabel, unit, growthStage,
                    ACTIVE_VERIFIED, true, firstPresent(source, provenance), acquisitionStart, acquisitionEnd, wms,
                    parseLegend(definition.legend(), styleName), null);
        } catch (Exception ignored) {
            return null;
        }
    }

    private PaddyConditionProductVO unavailable(int year, ProductDefinition definition) {
        return new PaddyConditionProductVO(year, definition.semanticKey(), definition.displayLabel(),
                definition.unit(), definition.growthStage(),
                definition.status(),
                false,
                "AUTHORITATIVE_MANIFEST",
                null, null, null,
                parseLegend(definition.legend(), null), null);
    }

    private PaddyConditionProductVO withPreview(PaddyConditionProductVO product) {
        PaddyConditionPreviewMetadataVO preview = previewAssets().get(
                previewKey(product.getYear(), product.getSemanticKey()));
        PaddyConditionLegendMetadataVO legend = product.getLegend();
        if (preview == null || legend == null || !Boolean.TRUE.equals(legend.getAvailable())
                || !product.getSemanticKey().equals(legend.getSemanticKey())
                || !product.getYear().equals(legend.getYear())
                || !preview.getChecksumSha256().equalsIgnoreCase(legend.getSourceVersion())) {
            throw new IllegalStateException(
                    "Paddy-condition preview/legend identity mismatch: "
                            + product.getYear() + "/" + product.getSemanticKey());
        }
        product.setPreview(preview);
        return product;
    }

    private CatalogContract catalogContract() {
        CatalogContract loaded = catalogContract;
        if (loaded != null) return loaded;
        synchronized (this) {
            if (catalogContract == null) catalogContract = loadCatalogContract();
            return catalogContract;
        }
    }

    private CatalogContract loadCatalogContract() {
        try (InputStream input = new ClassPathResource("paddy-condition/manifest.json").getInputStream()) {
            return parseCatalogContract(json().readTree(input));
        } catch (IllegalStateException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new IllegalStateException("Unable to load paddy-condition product manifest", exception);
        }
    }

    CatalogContract parseCatalogContract(JsonNode root) {
        JsonNode expectedNode = root.path("expectedCounts");
        JsonNode assetsNode = root.path("assets");
        if (!PRODUCT_CONTRACT.equals(text(root, "contract")) || !expectedNode.isObject() || !assetsNode.isArray()) {
            throw new IllegalStateException("Invalid paddy-condition product manifest contract");
        }

        Map<Integer, Integer> expectedCounts = new LinkedHashMap<>();
        expectedNode.fields().forEachRemaining(entry -> {
            try {
                int year = Integer.parseInt(entry.getKey());
                int count = entry.getValue().asInt(0);
                if (year <= 0 || count <= 0 || expectedCounts.putIfAbsent(year, count) != null) {
                    throw new IllegalStateException("Invalid paddy-condition expected count: " + entry.getKey());
                }
            } catch (NumberFormatException exception) {
                throw new IllegalStateException("Invalid paddy-condition year: " + entry.getKey(), exception);
            }
        });

        Map<Integer, List<ProductDefinition>> productsByYear = new LinkedHashMap<>();
        Set<String> productKeys = new LinkedHashSet<>();
        for (JsonNode asset : assetsNode) {
            int year = asset.path("year").asInt(0);
            String semanticKey = text(asset, "semanticKey");
            String displayLabel = text(asset, "displayLabel");
            String unit = text(asset, "unit");
            String growthStage = text(asset, "growthStage");
            String status = text(asset, "status");
            String sourceRelativePath = text(asset, "sourceRelativePath");
            String checksum = text(asset, "sha256");
            JsonNode legend = asset.path("legend");
            String key = previewKey(year, semanticKey);
            if (!expectedCounts.containsKey(year)
                    || !allPresent(semanticKey, displayLabel, unit, status, sourceRelativePath, checksum)
                    || !Set.of(SOURCE_RASTER_PENDING, SOURCE_DATA_REQUIRED).contains(status)
                    || !checksum.matches("(?i)^[a-f0-9]{64}$")
                    || !Boolean.TRUE.equals(parseLegend(legend, null).getAvailable())
                    || !productKeys.add(key)) {
                throw new IllegalStateException("Invalid paddy-condition product asset: " + key);
            }
            productsByYear.computeIfAbsent(year, ignored -> new ArrayList<>())
                    .add(new ProductDefinition(semanticKey, displayLabel, unit, growthStage, status, legend.deepCopy()));
        }

        int expectedTotal = 0;
        for (Map.Entry<Integer, Integer> expected : expectedCounts.entrySet()) {
            List<ProductDefinition> definitions = productsByYear.get(expected.getKey());
            if (definitions == null || definitions.size() != expected.getValue()) {
                throw new IllegalStateException("Incomplete paddy-condition product year: " + expected.getKey());
            }
            expectedTotal += expected.getValue();
        }
        if (productsByYear.size() != expectedCounts.size()
                || root.path("expectedTotal").asInt(0) != expectedTotal
                || assetsNode.size() != expectedTotal) {
            throw new IllegalStateException("Invalid paddy-condition product total");
        }

        Map<Integer, List<ProductDefinition>> immutableProducts = new LinkedHashMap<>();
        productsByYear.forEach((year, definitions) -> immutableProducts.put(year, List.copyOf(definitions)));
        return new CatalogContract(
                List.copyOf(immutableProducts.keySet()), Map.copyOf(expectedCounts), Map.copyOf(immutableProducts),
                Set.copyOf(productKeys));
    }

    private Map<String, PaddyConditionPreviewMetadataVO> previewAssets() {
        Map<String, PaddyConditionPreviewMetadataVO> loaded = previewAssets;
        if (loaded != null) return loaded;
        synchronized (this) {
            if (previewAssets == null) previewAssets = loadPreviewAssets();
            return previewAssets;
        }
    }

    private Map<String, PaddyConditionPreviewMetadataVO> loadPreviewAssets() {
        try (InputStream input = new ClassPathResource("paddy-condition/preview-manifest.json").getInputStream()) {
            return parsePreviewAssets(json().readTree(input));
        } catch (IllegalStateException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new IllegalStateException("Unable to load paddy-condition preview manifest", exception);
        }
    }

    Map<String, PaddyConditionPreviewMetadataVO> parsePreviewAssets(JsonNode root) {
        if (!PREVIEW_CONTRACT.equals(text(root, "contract"))
                || !PREVIEW_DISPLAY_CONTRACT.equals(text(root, "displayContract"))
                || !root.path("assets").isArray()) {
            throw new IllegalStateException("Invalid paddy-condition preview manifest contract");
        }

        Map<String, PaddyConditionPreviewMetadataVO> assets = new LinkedHashMap<>();
        Set<String> objectKeys = new LinkedHashSet<>();
        Set<String> expectedKeys = catalogContract().productKeys();
        for (JsonNode asset : root.path("assets")) {
            int year = asset.path("year").asInt(0);
            int sourceYear = asset.path("sourceYear").asInt(0);
            String semanticKey = text(asset, "semanticKey");
            String assetId = text(asset, "assetId");
            String version = text(asset, "version");
            String contentHash = text(asset, "contentHash");
            String filename = text(asset, "filename");
            String mediaType = text(asset, "mediaType");
            String checksum = text(asset, "checksumSha256");
            long authoritativeBytes = asset.path("authoritativeBytes").asLong(0);
            String authoritativeObjectKey = text(asset, "authoritativeObjectKey");
            String sourceType = text(asset, "sourceType");
            String sourceReference = text(asset, "sourceReference");
            String displayFilename = text(asset, "displayFilename");
            String displayChecksum = text(asset, "displayChecksumSha256");
            long displayBytes = asset.path("displayBytes").asLong(0);
            String displayObjectKey = text(asset, "displayObjectKey");
            PaddyConditionPreviewDisplayMetadataVO display = parsePreviewDisplay(asset.path("display"));
            String expectedAssetId = "paddy-condition/" + year + "/" + semanticKey;
            String expectedAuthoritativeObjectKey = "paddy-condition/authoritative/" + year + "/"
                    + semanticKey + "/" + checksum + ".jpg";
            String expectedDisplayObjectKey = "paddy-condition/preview/" + year + "/"
                    + semanticKey + "/" + displayChecksum + ".jpg";

            String key = previewKey(year, semanticKey);
            if (!expectedKeys.contains(key) || sourceYear != year
                    || !allPresent(semanticKey, assetId, version, contentHash, filename, mediaType, checksum,
                            authoritativeObjectKey, sourceType, sourceReference)
                    || !assetId.equals(expectedAssetId) || !version.equals(displayChecksum)
                    || !contentHash.equals(displayChecksum)
                    || filename.contains("/") || filename.contains("\\")
                    || !"image/jpeg".equals(mediaType) || !"AUTHORITATIVE_JPG".equals(sourceType)
                    || authoritativeBytes <= 0 || !checksum.matches("(?i)^[a-f0-9]{64}$")
                    || !authoritativeObjectKey.equals(expectedAuthoritativeObjectKey)
                    || sourceReference.contains("\\")
                    || !sourceReference.endsWith("/" + filename) || display == null
                    || !allPresent(displayFilename, displayChecksum, displayObjectKey)
                    || displayFilename.contains("/") || displayFilename.contains("\\")
                    || displayBytes <= 0 || !displayObjectKey.equals(expectedDisplayObjectKey)
                    || !displayChecksum.matches("(?i)^[a-f0-9]{64}$")
                    || !objectKeys.add(authoritativeObjectKey) || !objectKeys.add(displayObjectKey)) {
                throw new IllegalStateException("Invalid paddy-condition preview asset: " + year + "/" + semanticKey);
            }

            String originalAssetUrl = assetUrl(authoritativeObjectKey);
            String displayPreviewUrl = assetUrl(displayObjectKey);
            PaddyConditionPreviewMetadataVO preview = new PaddyConditionPreviewMetadataVO(
                    sourceYear, filename, originalAssetUrl, mediaType, checksum.toLowerCase(), sourceType, sourceReference,
                    displayFilename, displayPreviewUrl, displayChecksum.toLowerCase(), display,
                    assetId, version.toLowerCase(), contentHash.toLowerCase(), displayPreviewUrl, originalAssetUrl,
                    display.getDisplayWidth(), display.getDisplayHeight(), displayBytes, mediaType);
            if (assets.putIfAbsent(key, preview) != null) {
                throw new IllegalStateException("Duplicate paddy-condition preview asset: " + key);
            }
        }
        if (!assets.keySet().equals(expectedKeys)) {
            throw new IllegalStateException("Incomplete paddy-condition preview manifest");
        }
        return Map.copyOf(assets);
    }

    private String assetUrl(String objectKey) {
        String basePath = StringUtils.hasText(assetBasePath) ? assetBasePath.trim() : "/paddy-assets";
        String bucket = StringUtils.hasText(assetBucket) ? assetBucket.trim() : "";
        while (basePath.endsWith("/")) basePath = basePath.substring(0, basePath.length() - 1);
        if (!basePath.startsWith("/") || basePath.contains("\\") || basePath.contains("..")
                || !bucket.matches("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")) {
            throw new IllegalStateException("Invalid paddy-condition asset delivery configuration");
        }
        return basePath + "/" + bucket + "/" + objectKey;
    }

    private PaddyConditionPreviewDisplayMetadataVO parsePreviewDisplay(JsonNode display) {
        int sourceWidth = display.path("sourceWidth").asInt(0);
        int sourceHeight = display.path("sourceHeight").asInt(0);
        JsonNode crop = display.path("safeCropRect");
        int x = crop.path("x").asInt(-1);
        int y = crop.path("y").asInt(-1);
        int width = crop.path("width").asInt(0);
        int height = crop.path("height").asInt(0);
        double displayAspectRatio = display.path("displayAspectRatio").asDouble(0);
        String cropSource = text(display, "cropSource");
        boolean cropVerified = display.path("cropVerified").asBoolean(false);
        boolean legendEmbedded = display.path("legendEmbedded").asBoolean(false);
        int displayWidth = display.path("displayWidth").asInt(0);
        int displayHeight = display.path("displayHeight").asInt(0);
        boolean reviewedCrop = cropVerified
                && "OUTER_CONNECTED_NEAR_WHITE_MARGIN_REVIEWED".equals(cropSource);
        boolean fullImageFallback = !cropVerified
                && "FULL_IMAGE_FAIL_CLOSED".equals(cropSource)
                && x == 0 && y == 0 && width == sourceWidth && height == sourceHeight;
        double actualAspectRatio = height > 0 ? (double) width / height : 0;

        if (!display.isObject() || sourceWidth <= 0 || sourceHeight <= 0
                || x < 0 || y < 0 || width <= 0 || height <= 0
                || (long) x + width > sourceWidth || (long) y + height > sourceHeight
                || displayAspectRatio <= 0 || Math.abs(displayAspectRatio - actualAspectRatio) > 0.000001
                || !display.has("legendEmbedded") || !legendEmbedded
                || displayWidth <= 0 || displayHeight <= 0
                || (!reviewedCrop && !fullImageFallback)) return null;

        return new PaddyConditionPreviewDisplayMetadataVO(
                sourceWidth, sourceHeight,
                new PaddyConditionPreviewCropRectVO(x, y, width, height),
                displayAspectRatio, true, cropSource, cropVerified, displayWidth, displayHeight);
    }

    private static String previewKey(int year, String semanticKey) {
        return year + "/" + semanticKey;
    }

    // Missing or malformed structured metadata fails closed. The manifest is the
    // runtime authority, so no shared database mutation is needed for legend parity.
    private PaddyConditionLegendMetadataVO parseLegend(JsonNode node, String styleName) {
        PaddyConditionLegendMetadataVO legend = new PaddyConditionLegendMetadataVO(false, "image/png", styleName);
        JsonNode classes = node.path("legend_classes");
        JsonNode breaks = node.path("breaks");
        JsonNode labels = node.path("labels");
        JsonNode colors = node.path("colors");
        JsonNode applicableYears = node.path("applicable_years");
        if (!allPresent(text(node, "semantic_key"), text(node, "legend_title"), text(node, "legend_unit"),
                text(node, "classification_type"), text(node, "nodata_color"), text(node, "nodata_label"),
                text(node, "nodata_rendering"), text(node, "source"), text(node, "source_version"))
                || node.path("year").asInt(0) <= 0
                || !"DISCRETE_INTERVALS".equals(text(node, "classification_type"))
                || !"AUTHORITATIVE_JPG".equals(text(node, "source"))
                || !"TRANSPARENT_WMS_WHITE_JPG".equals(text(node, "nodata_rendering"))
                || !text(node, "source_version").matches("(?i)^[a-f0-9]{64}$")
                || !applicableYears.isArray() || applicableYears.size() != 1
                || applicableYears.get(0).asInt(0) != node.path("year").asInt(0)
                || !breaks.isArray() || breaks.size() != 3
                || !labels.isArray() || labels.size() != 4
                || !colors.isArray() || colors.size() != 4
                || !classes.isArray() || classes.size() != 4) return legend;
        double previousMax = Double.NEGATIVE_INFINITY;
        for (int index = 0; index < 4; index++) {
            JsonNode item = classes.get(index);
            String color = text(item, "color");
            String label = text(item, "label");
            if (item.path("order").asInt() != index + 1 || !StringUtils.hasText(text(item, "label"))
                    || label == null || !label.matches("^(?:[<>]-?\\d+(?:\\.[1-9])?|-?\\d+(?:\\.[1-9])? - -?\\d+(?:\\.[1-9])?)$")
                    || color == null || !color.matches("^#[0-9A-Fa-f]{6}$")
                    || !label.equals(labels.get(index).asText())
                    || !color.equalsIgnoreCase(colors.get(index).asText())
                    || !(index == 2 ? "MIN_INCLUSIVE_MAX_INCLUSIVE"
                        : index == 3 ? "MIN_EXCLUSIVE_MAX_EXCLUSIVE"
                        : "MIN_INCLUSIVE_MAX_EXCLUSIVE").equals(text(item, "operator"))) return legend;
            if (index == 0 ? !item.path("min").isNull()
                    : !item.path("min").isNumber() || item.path("min").asDouble() != previousMax) return legend;
            if (index == 3) {
                if (!item.path("max").isNull()) return legend;
            } else {
                if (!item.path("max").isNumber()) return legend;
                double max = item.path("max").asDouble();
                if (!Double.isFinite(max) || max <= previousMax) return legend;
                if (!breaks.get(index).isNumber() || breaks.get(index).asDouble() != max) return legend;
                previousMax = max;
            }
        }
        legend.setAvailable(true);
        legend.setLegendTitle(text(node, "legend_title"));
        legend.setLegendUnit(text(node, "legend_unit"));
        legend.setLegendClasses(classes.deepCopy());
        legend.setSemanticKey(text(node, "semantic_key"));
        legend.setYear(node.path("year").asInt());
        legend.setApplicableYears(applicableYears.deepCopy());
        legend.setClassificationType(text(node, "classification_type"));
        legend.setBreaks(breaks.deepCopy());
        legend.setLabels(labels.deepCopy());
        legend.setColors(colors.deepCopy());
        legend.setNodataColor(text(node, "nodata_color"));
        legend.setNodataLabel(text(node, "nodata_label"));
        legend.setNodataRendering(text(node, "nodata_rendering"));
        legend.setSource(text(node, "source"));
        legend.setSourceVersion(text(node, "source_version").toLowerCase());
        return legend;
    }

    private static ProductDefinition findDefinition(List<ProductDefinition> definitions, String semanticKey) {
        if (!StringUtils.hasText(semanticKey)) return null;
        return definitions.stream()
                .filter(definition -> definition.semanticKey().equals(semanticKey))
                .findFirst()
                .orElse(null);
    }

    private void assertSupportedYear(int year) {
        if (!catalogContract().expectedCounts().containsKey(year)) {
            throw new IllegalArgumentException("Unsupported paddy-condition catalog year: " + year);
        }
    }

    private ObjectMapper json() {
        return objectMapper == null ? new ObjectMapper() : objectMapper;
    }

    private static String firstText(JsonNode node, String... fields) {
        for (String field : fields) {
            String value = text(node, field);
            if (StringUtils.hasText(value)) return value;
        }
        return null;
    }

    private static String text(JsonNode node, String field) {
        String value = node.path(field).asText("").trim();
        return value.isEmpty() ? null : value;
    }

    private static String firstPresent(String preferred, String fallback) {
        return StringUtils.hasText(preferred) ? preferred : fallback;
    }

    private static String trim(String value) {
        return StringUtils.hasText(value) ? value.trim() : null;
    }

    private static boolean allPresent(String... values) {
        for (String value : values) if (!StringUtils.hasText(value)) return false;
        return true;
    }

    record CatalogContract(
            List<Integer> years,
            Map<Integer, Integer> expectedCounts,
            Map<Integer, List<ProductDefinition>> productsByYear,
            Set<String> productKeys) {}

    record ProductDefinition(
            String semanticKey,
            String displayLabel,
            String unit,
            String growthStage,
            String status,
            JsonNode legend) {}
}
