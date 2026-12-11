package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SpatialServiceAreaControllerContractTest {

    @Test
    void serviceAreaAoiRouteMatchesFrontendApiBase() throws Exception {
        Path controller = Path.of(
                "../smart-rice-business/src/main/java/com/smartrice/gis/web/business/SpatialServiceAreaController.java")
                .normalize();
        String source = Files.readString(controller, StandardCharsets.UTF_8);
        assertTrue(source.contains("@RequestMapping(\"/business/service-area\")"));
        assertTrue(source.contains("@PostMapping(\"/scope/aoi\")"));
        assertTrue(source.contains("ServiceAreaAoiScopeBO"));
        assertFalse(source.contains("FarmAoiScopeBO"),
                "Shanghai service-area AOI classification must not require a Farm identifier");
        assertFalse(source.contains("@RequestMapping(\"/api/business/service-area\")"),
                "Vite already owns the /api proxy prefix; the backend route must not duplicate it");
    }
}
