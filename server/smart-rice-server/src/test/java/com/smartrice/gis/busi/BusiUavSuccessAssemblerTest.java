package com.smartrice.gis.busi;

import com.smartrice.gis.service.busi.BusiUavSuccessAssembler;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class BusiUavSuccessAssemblerTest {

    @Test
    void buildArtifactManifest_reusesRgbDownloadUrlsAndUploadMode() {
        Map<String, Object> data = Map.of(
                "task_dir", "99",
                "upload_mode", "single_band",
                "mapService", Map.of("wmsUrl", "http://gs/wms", "layerName", "uav_99"),
                "mapServices", List.of(Map.of("layerKind", "prescription_map", "wmsUrl", "http://gs/wms"))
        );
        Map<String, Object> manifest = BusiUavSuccessAssembler.buildArtifactManifest(99L, data);
        assertEquals("/business/busi/prescription-task/99/download/tif", manifest.get("prescriptionTifUrl"));
        assertEquals("single_band", manifest.get("uploadMode"));
        assertNotNull(manifest.get("mapService"));
    }

    @Test
    void buildArtifactManifest_setsThematicAvailableFromPayload() {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("task_dir", "99");
        data.put("upload_mode", "single_band");
        data.put("thematic_files", List.of(
                "fertilizer_thematic_rgb.png",
                "agb_thematic_rgb.png"));
        data.put("mapService", Map.of("wmsUrl", "http://gs/wms", "layerName", "uav_99"));

        Map<String, Object> manifest = BusiUavSuccessAssembler.buildArtifactManifest(99L, data);

        @SuppressWarnings("unchecked")
        List<String> thematic = (List<String>) manifest.get("thematicAvailable");
        assertNotNull(thematic);
        assertEquals(2, thematic.size());
        assertEquals("fertilizer_thematic_rgb.png", thematic.get(0));
        @SuppressWarnings("unchecked")
        Map<String, Object> display = (Map<String, Object>) manifest.get("displayArtifacts");
        assertNotNull(display);
        assertEquals(thematic, display.get("thematic"));
    }

    @Test
    void buildArtifactManifest_withoutThematicFiles_omitsThematicAvailable() {
        Map<String, Object> data = Map.of(
                "task_dir", "99",
                "upload_mode", "multi_band");
        Map<String, Object> manifest = BusiUavSuccessAssembler.buildArtifactManifest(99L, data);
        assertNull(manifest.get("thematicAvailable"));
        @SuppressWarnings("unchecked")
        Map<String, Object> display = (Map<String, Object>) manifest.get("displayArtifacts");
        assertNotNull(display);
        assertTrue(((List<?>) display.get("thematic")).isEmpty());
    }

    @Test
    void buildResultSummary_includesUploadMode() {
        Map<String, Object> data = Map.of(
                "mode", "async",
                "uploadMode", "multi_band",
                "stats", Map.of("mean", 1.2)
        );
        Map<String, Object> summary = BusiUavSuccessAssembler.buildResultSummary(data);
        assertEquals("multi_band", summary.get("uploadMode"));
        assertEquals("async", summary.get("mode"));
        assertNotNull(summary.get("stats"));
    }
}
