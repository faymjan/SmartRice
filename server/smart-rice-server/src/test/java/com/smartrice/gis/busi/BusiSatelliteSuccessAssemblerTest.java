package com.smartrice.gis.busi;

import com.smartrice.gis.service.busi.BusiSatelliteSuccessAssembler;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * TDD：卫星 succeeded payload → busi summary/manifest。
 */
class BusiSatelliteSuccessAssemblerTest {

    @Test
    void buildArtifactManifest_usesBusiDownloadUrlsAndMapService() {
        Map<String, Object> data = Map.of(
                "prescription_file", "auto_rx/auto_RX_abc.tif",
                "preview_download_url", "/files/preview.png",
                "prescription_zip_file", "auto_rx/auto_RX_abc.zip",
                "mode", "quantitative",
                "mapService", Map.of("wmsUrl", "http://gs/wms", "layerName", "rx_1"),
                "mapServices", List.of(Map.of("layerKind", "prescription_map", "wmsUrl", "http://gs/wms")),
                "runId", "88"
        );
        Map<String, Object> manifest = BusiSatelliteSuccessAssembler.buildArtifactManifest(42L, data);
        assertEquals("/business/busi/prescription-task/42/download/tif", manifest.get("prescriptionTifUrl"));
        assertEquals("auto_rx/auto_RX_abc.tif", manifest.get("satellitePrescriptionRel"));
        assertNotNull(manifest.get("mapService"));
        assertNotNull(manifest.get("mapServices"));
        assertEquals("88", String.valueOf(manifest.get("runId")));
    }

    @Test
    void buildArtifactManifest_includesDisplayArtifactsAndPdfUrl() {
        Map<String, Object> data = Map.of(
                "prescription_file", "out/fertilizer_rgb.tif",
                "thematic_files", List.of("fertilizer_thematic_rgb.png", "cluster_thematic_rgb.png"),
                "pdf_file", "analysis_report_rgb.pdf",
                "runId", "99"
        );
        Map<String, Object> manifest = BusiSatelliteSuccessAssembler.buildArtifactManifest(7L, data);
        assertEquals("/business/busi/prescription-task/7/download/pdf", manifest.get("pdfUrl"));
        @SuppressWarnings("unchecked")
        Map<String, Object> display = (Map<String, Object>) manifest.get("displayArtifacts");
        assertNotNull(display);
        assertEquals("analysis_report_rgb.pdf", display.get("pdf"));
        @SuppressWarnings("unchecked")
        List<String> thematic = (List<String>) display.get("thematic");
        assertEquals(2, thematic.size());
        assertEquals(List.of("fertilizer_thematic_rgb.png", "cluster_thematic_rgb.png"),
                manifest.get("thematicAvailable"));
    }

    @Test
    void buildArtifactManifest_omitsThematicWhenNoFiles() {
        Map<String, Object> data = Map.of(
                "prescription_file", "out/fertilizer_rgb.tif",
                "runId", "1"
        );
        Map<String, Object> manifest = BusiSatelliteSuccessAssembler.buildArtifactManifest(7L, data);
        @SuppressWarnings("unchecked")
        Map<String, Object> display = (Map<String, Object>) manifest.get("displayArtifacts");
        assertNotNull(display);
        @SuppressWarnings("unchecked")
        List<String> thematic = (List<String>) display.get("thematic");
        assertTrue(thematic == null || thematic.isEmpty());
        assertNull(manifest.get("thematicAvailable"));
    }

    @Test
    void buildResultSummary_copiesLegendConfig() {
        Map<String, Object> data = Map.of(
                "mode", "quantitative",
                "legend_config", Map.of("kind", "dose_threshold", "zones", List.of())
        );
        Map<String, Object> summary = BusiSatelliteSuccessAssembler.buildResultSummary(data);
        assertNotNull(summary.get("legend_config"));
    }

    @Test
    void buildResultSummary_preservesStacRadiometryProvenanceAndValidity() {
        Map<String, Object> data = Map.of(
                "scientific_validity", Map.of("status", "VALID"),
                "satellite_source_provenance", Map.of(
                        "stac_item_id", "S2_TEST",
                        "radiometry", Map.of("red", Map.of("scale", 0.0001, "offset", -0.1))),
                "satellite_result_provenance_gap", Map.of("status", "NONE")
        );
        Map<String, Object> summary = BusiSatelliteSuccessAssembler.buildResultSummary(data);
        assertEquals("VALID", ((Map<?, ?>) summary.get("scientific_validity")).get("status"));
        assertNotNull(summary.get("satellite_source_provenance"));
        assertNotNull(summary.get("satellite_result_provenance_gap"));
    }
}
