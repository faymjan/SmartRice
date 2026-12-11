package com.smartrice.gis.service.busi;

import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 从卫星算法 succeeded payload.result 组装 busi artifactManifest / resultSummary。
 */
public final class BusiSatelliteSuccessAssembler {

    private BusiSatelliteSuccessAssembler() {
    }

    public static Map<String, Object> buildResultSummary(Map<String, Object> data) {
        Map<String, Object> summary = new LinkedHashMap<>();
        copyIfPresent(data, summary, "mode");
        copyIfPresent(data, summary, "message");
        copyIfPresent(data, summary, "statistics");
        copyIfPresent(data, summary, "nitrogen_statistics");
        copyIfPresent(data, summary, "recommendation_summary");
        copyIfPresent(data, summary, "execution_layer");
        copyIfPresent(data, summary, "mode_decision");
        copyIfPresent(data, summary, "quality_trace");
        copyIfPresent(data, summary, "actionable_explain");
        copyIfPresent(data, summary, "candidate_scenes");
        copyIfPresent(data, summary, "scene_metadata");
        copyIfPresent(data, summary, "index_type");
        copyIfPresent(data, summary, "crop_type");
        copyIfPresent(data, summary, "legend_config");
        copyIfPresent(data, summary, "canonical_execution");
        copyIfPresent(data, summary, "scientific_validity");
        copyIfPresent(data, summary, "satellite_source_provenance");
        copyIfPresent(data, summary, "satellite_result_provenance_gap");
        return summary;
    }

    public static Map<String, Object> buildArtifactManifest(Long taskId, Map<String, Object> data) {
        String prescriptionRel = firstNonBlank(
                asString(data.get("prescription_file")),
                asString(data.get("prescription_rel")));
        String previewRel = firstNonBlank(
                asString(data.get("preview_file")),
                asString(data.get("preview_rel")),
                prescriptionRel);
        String zipRel = firstNonBlank(
                asString(data.get("prescription_zip_file")),
                asString(data.get("prescription_zip_rel")));
        String renderRel = firstNonBlank(
                asString(data.get("render_file")),
                previewRel,
                prescriptionRel);

        String base = "/business/busi/prescription-task/" + taskId;
        Map<String, Object> manifest = new LinkedHashMap<>();
        manifest.put("prescriptionTifUrl", base + "/download/tif");
        manifest.put("overlayPngUrl", base + "/download/overlay");
        manifest.put("zipUrl", base + "/download/zip");
        manifest.put("pdfUrl", base + "/download/pdf");
        manifest.put("tileMetaUrl", base + "/render-tiles/meta");
        manifest.put("tileUrlTemplate", base + "/render-tiles/{z}/{x}/{y}.png");

        List<String> thematic = resolveThematicFiles(data);
        String pdfName = resolvePdfFile(data);
        Map<String, Object> displayArtifacts = new LinkedHashMap<>();
        displayArtifacts.put("pdf", pdfName);
        displayArtifacts.put("thematic", thematic);
        manifest.put("displayArtifacts", displayArtifacts);
        if (!thematic.isEmpty()) {
            manifest.put("thematicAvailable", thematic);
        }

        copyIfPresent(data, manifest, "qr_code_base64", "qrCodeBase64");
        copyIfPresent(data, manifest, "statistics");
        if (data.get("execution_layer") != null) {
            manifest.put("legend", data.get("execution_layer"));
        }

        if (StringUtils.hasText(prescriptionRel)) {
            manifest.put("satellitePrescriptionRel", prescriptionRel);
        }
        if (StringUtils.hasText(previewRel)) {
            manifest.put("satellitePreviewRel", previewRel);
        }
        if (StringUtils.hasText(zipRel)) {
            manifest.put("satelliteZipRel", zipRel);
        }
        if (StringUtils.hasText(renderRel)) {
            manifest.put("satelliteRenderRel", renderRel);
        }

        Object mapService = data.get("mapService");
        if (mapService == null) {
            mapService = data.get("map_service");
        }
        if (mapService instanceof Map<?, ?> ms) {
            @SuppressWarnings("unchecked")
            Map<String, Object> copy = new LinkedHashMap<>((Map<String, Object>) ms);
            manifest.put("mapService", copy);
            Object wmsUrl = copy.get("wmsUrl");
            if (wmsUrl == null) {
                wmsUrl = copy.get("wms_url");
            }
            if (wmsUrl != null) {
                manifest.put("wmsUrl", wmsUrl);
            }
        } else {
            Object wmsUrl = data.get("wmsUrl");
            if (wmsUrl != null) {
                manifest.put("wmsUrl", wmsUrl);
            }
        }

        List<Map<String, Object>> services = extractMapServices(data);
        if (!services.isEmpty()) {
            manifest.put("mapServices", services);
            if (!(manifest.get("mapService") instanceof Map<?, ?>)) {
                manifest.put("mapService", services.get(0));
            }
        }

        String algorithmRunId = firstNonBlank(
                asString(data.get("runId")),
                asString(data.get("run_id")),
                asString(data.get("algorithmRunId")));
        if (!StringUtils.hasText(algorithmRunId) && mapService instanceof Map<?, ?> ms) {
            algorithmRunId = firstNonBlank(
                    asString(ms.get("runId")),
                    asString(ms.get("run_id")),
                    asString(ms.get("publishId")),
                    asString(ms.get("publish_id")));
        }
        if (StringUtils.hasText(algorithmRunId)) {
            manifest.put("algorithmRunId", algorithmRunId.trim());
            manifest.put("runId", algorithmRunId.trim());
        }

        Object downloadAssets = data.get("download_assets");
        if (downloadAssets instanceof Map<?, ?> assetsMap) {
            Object renderTiles = assetsMap.get("render_tiles");
            if (renderTiles instanceof Map<?, ?> tilesMap) {
                manifest.put("satelliteTileMetaPath", asString(tilesMap.get("meta_url")));
                manifest.put("satelliteTileUrlTemplate", asString(tilesMap.get("tile_url_template")));
            }
        }
        return manifest;
    }

    @SuppressWarnings("unchecked")
    private static List<String> resolveThematicFiles(Map<String, Object> data) {
        List<String> out = new ArrayList<>();
        Object display = data.get("display_artifacts");
        if (display instanceof Map<?, ?> dm) {
            Object thematic = dm.get("thematic");
            if (thematic instanceof List<?> list) {
                for (Object item : list) {
                    String name = asString(item);
                    if (StringUtils.hasText(name)) {
                        out.add(name.trim());
                    }
                }
            }
        }
        if (out.isEmpty()) {
            Object raw = data.get("thematic_files");
            if (raw instanceof List<?> list) {
                for (Object item : list) {
                    String name = asString(item);
                    if (StringUtils.hasText(name)) {
                        out.add(name.trim());
                    }
                }
            }
        }
        // 无真实产物列表时不默认挂专题名，避免 FE 404
        return out;
    }

    private static String resolvePdfFile(Map<String, Object> data) {
        Object display = data.get("display_artifacts");
        if (display instanceof Map<?, ?> dm) {
            String pdf = asString(dm.get("pdf"));
            if (StringUtils.hasText(pdf)) {
                return pdf.trim();
            }
        }
        String pdfFile = asString(data.get("pdf_file"));
        if (StringUtils.hasText(pdfFile)) {
            return pdfFile.trim();
        }
        return "analysis_report_rgb.pdf";
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> extractMapServices(Map<String, Object> data) {
        Object raw = data.get("mapServices");
        if (raw == null) {
            raw = data.get("map_services");
        }
        if (!(raw instanceof List<?> list) || list.isEmpty()) {
            return List.of();
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> m) {
                out.add(new LinkedHashMap<>((Map<String, Object>) m));
            }
        }
        return out;
    }

    private static void copyIfPresent(Map<String, Object> source, Map<String, Object> target, String key) {
        Object v = source.get(key);
        if (v != null) {
            target.put(key, v);
        }
    }

    private static void copyIfPresent(Map<String, Object> source, Map<String, Object> target,
                                       String fromKey, String toKey) {
        Object v = source.get(fromKey);
        if (v != null) {
            target.put(toKey, v);
        }
    }

    private static String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private static String firstNonBlank(String... values) {
        if (values == null) {
            return null;
        }
        for (String v : values) {
            if (StringUtils.hasText(v)) {
                return v;
            }
        }
        return null;
    }
}
