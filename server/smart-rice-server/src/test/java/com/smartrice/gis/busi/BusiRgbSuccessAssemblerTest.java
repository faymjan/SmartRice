package com.smartrice.gis.busi;

import com.smartrice.gis.service.busi.BusiRgbSuccessAssembler;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class BusiRgbSuccessAssemblerTest {

    @Test
    void buildResultSummary_preservesCanonicalScientificValidity() {
        Map<String, Object> data = Map.of(
                "canonical_execution", Map.of("source_commit", "fixture-source-identity"),
                "scientific_validity", Map.of("status", "VALID", "scientific_provenance", "PARTIAL")
        );
        Map<String, Object> summary = BusiRgbSuccessAssembler.buildResultSummary(data);
        assertNotNull(summary.get("canonical_execution"));
        assertEquals("VALID", ((Map<?, ?>) summary.get("scientific_validity")).get("status"));
    }

    @Test
    void buildArtifactManifest_usesBusiDownloadUrlsAndMapService() {
        Map<String, Object> data = Map.of(
                "task_dir", "42",
                "mapService", Map.of("wmsUrl", "http://gs/wms", "layerName", "L1"),
                "mapServices", List.of(Map.of("layerKind", "prescription_map", "wmsUrl", "http://gs/wms"))
        );
        Map<String, Object> manifest = BusiRgbSuccessAssembler.buildArtifactManifest(42L, data);
        assertEquals("/business/busi/prescription-task/42/download/tif", manifest.get("prescriptionTifUrl"));
        assertEquals("42", manifest.get("taskDir"));
        assertTrue(String.valueOf(manifest.get("satellitePrescriptionRel")).contains("fertilizer_rgb.tif"));
        assertNotNull(manifest.get("mapService"));
        assertNotNull(manifest.get("mapServices"));
    }
}
