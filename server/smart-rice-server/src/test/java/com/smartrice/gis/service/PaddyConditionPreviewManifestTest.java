package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PaddyConditionPreviewManifestTest {
    private final ObjectMapper json = new ObjectMapper();
    private final PaddyConditionProductRegistryService service = new PaddyConditionProductRegistryService();

    @Test
    void manifestCoversEveryRegisteredAssetWithContentAddressedObjectKeys() throws Exception {
        JsonNode previewRoot = manifest();
        JsonNode productAssets = json.readTree(Files.readString(
                Path.of("..", "..", "deploy", "paddy", "manifest.json"))).path("assets");
        Map<String, JsonNode> previewByKey = new HashMap<>();

        for (JsonNode preview : previewRoot.path("assets")) {
            String key = key(preview);
            assertEquals(null, previewByKey.put(key, preview), key);
            assertEquals(preview.path("year"), preview.path("sourceYear"), key);
            assertEquals("AUTHORITATIVE_JPG", preview.path("sourceType").asText(), key);
            assertEquals("image/jpeg", preview.path("mediaType").asText(), key);
            int year = preview.path("year").asInt();
            String semanticKey = preview.path("semanticKey").asText();
            String authoritativeHash = preview.path("checksumSha256").asText();
            String displayHash = preview.path("displayChecksumSha256").asText();
            assertEquals("paddy-condition/" + year + "/" + semanticKey,
                    preview.path("assetId").asText(), key);
            assertEquals(displayHash, preview.path("version").asText(), key);
            assertEquals(displayHash, preview.path("contentHash").asText(), key);
            assertTrue(preview.path("authoritativeBytes").asLong(0) > 0, key);
            assertTrue(preview.path("displayBytes").asLong(0) > 0, key);
            assertEquals("paddy-condition/authoritative/" + year + "/" + semanticKey
                    + "/" + authoritativeHash + ".jpg", preview.path("authoritativeObjectKey").asText(), key);
            assertEquals("paddy-condition/preview/" + year + "/" + semanticKey
                    + "/" + displayHash + ".jpg", preview.path("displayObjectKey").asText(), key);
            assertFalse(preview.has("url"), key);
            assertFalse(preview.has("displayUrl"), key);
            JsonNode display = preview.path("display");
            JsonNode crop = display.path("safeCropRect");
            assertTrue(display.path("sourceWidth").asInt(0) > 0, key);
            assertTrue(display.path("sourceHeight").asInt(0) > 0, key);
            assertTrue(display.path("legendEmbedded").asBoolean(false), key);
            assertTrue(display.path("cropVerified").asBoolean(false), key);
            assertTrue(crop.path("x").asInt(-1) >= 0, key);
            assertTrue(crop.path("y").asInt(-1) >= 0, key);
            assertTrue(crop.path("width").asInt(0) > 0, key);
            assertTrue(crop.path("height").asInt(0) > 0, key);
            assertTrue(crop.path("x").asInt(0) + crop.path("width").asInt(0)
                    <= display.path("sourceWidth").asInt(0), key);
            assertTrue(crop.path("y").asInt(0) + crop.path("height").asInt(0)
                    <= display.path("sourceHeight").asInt(0), key);

            assertEquals(preview.path("year").asInt(), preview.path("sourceYear").asInt(), key);
        }

        Set<String> productKeys = new HashSet<>();
        for (JsonNode product : productAssets) productKeys.add(key(product));
        assertEquals(productKeys, previewByKey.keySet());
        assertEquals(16, previewByKey.size());
    }

    @Test
    void missingAssetDuplicateMappingAndCrossYearFallbackFailClosed() throws Exception {
        JsonNode missing = manifest();
        ((ArrayNode) missing.path("assets")).remove(0);
        assertThrows(IllegalStateException.class, () -> service.parsePreviewAssets(missing));

        JsonNode duplicate = manifest();
        ArrayNode duplicateAssets = (ArrayNode) duplicate.path("assets");
        duplicateAssets.add(duplicateAssets.get(0).deepCopy());
        assertThrows(IllegalStateException.class, () -> service.parsePreviewAssets(duplicate));

        JsonNode crossYear = manifest();
        ((com.fasterxml.jackson.databind.node.ObjectNode) crossYear.path("assets").get(0)).put("sourceYear", 2026);
        assertThrows(IllegalStateException.class, () -> service.parsePreviewAssets(crossYear));

        JsonNode duplicateObjectKey = manifest();
        ArrayNode assets = (ArrayNode) duplicateObjectKey.path("assets");
        var first = (com.fasterxml.jackson.databind.node.ObjectNode) assets.get(0);
        var second = (com.fasterxml.jackson.databind.node.ObjectNode) assets.get(1);
        second.put("displayObjectKey", first.path("displayObjectKey").asText());
        assertThrows(IllegalStateException.class, () -> service.parsePreviewAssets(duplicateObjectKey));
    }

    private JsonNode manifest() throws Exception {
        try (InputStream input = getClass().getResourceAsStream("/paddy-condition/preview-manifest.json")) {
            assertNotNull(input);
            return json.readTree(input);
        }
    }

    private static String key(JsonNode asset) {
        return asset.path("year").asText() + "/" + asset.path("semanticKey").asText();
    }

}
