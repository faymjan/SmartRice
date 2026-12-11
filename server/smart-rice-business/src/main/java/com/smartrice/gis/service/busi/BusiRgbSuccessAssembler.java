package com.smartrice.gis.service.busi;

import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 从算法 succeeded payload.result 组装 busi artifactManifest / resultSummary。
 */
public final class BusiRgbSuccessAssembler {

    private BusiRgbSuccessAssembler() {
    }

    public static Map<String, Object> buildResultSummary(Map<String, Object> data) {
        Map<String, Object> summary = new LinkedHashMap<>();
        copyIfPresent(data, summary, "mode");
        Object message = data.get("message");
        if (message instanceof String msg && StringUtils.hasText(msg)) {
            summary.put("message", msg.replace("，正在渲染结果...", "").replace("正在渲染结果...", "").trim());
        }
        copyIfPresent(data, summary, "stats");
        copyIfPresent(data, summary, "statistics");
        copyIfPresent(data, summary, "canonical_execution");
        copyIfPresent(data, summary, "scientific_validity");
        return summary;
    }

    public static Map<String, Object> buildArtifactManifest(Long taskId, Map<String, Object> data) {
        String taskDir = firstNonBlank(
                asString(data.get("task_dir")),
                extractTaskDirFromOutputDir(asString(data.get("output_dir"))),
                taskId == null ? null : String.valueOf(taskId));
        String prescriptionRel = firstNonBlank(
                asString(data.get("prescription_file")),
                asString(data.get("prescription_rel")),
                asString(data.get("fertilizer_f_tif")),
                joinRel(taskDir, "fertilizer_rgb.tif"));
        String previewRel = firstNonBlank(
                asString(data.get("preview_file")),
                asString(data.get("preview_rel")),
                joinRel(taskDir, "prescription_preview_rgb.png"),
                joinRel(taskDir, "fertilizer_overlay.png"),
                prescriptionRel);

        String base = "/business/busi/prescription-task/" + taskId;
        Map<String, Object> manifest = new LinkedHashMap<>();
        manifest.put("prescriptionTifUrl", base + "/download/tif");
        manifest.put("overlayPngUrl", base + "/download/overlay");
        manifest.put("zipUrl", base + "/download/zip");
        manifest.put("pdfUrl", base + "/download/pdf");
        manifest.put("satellitePrescriptionRel", prescriptionRel);
        manifest.put("satellitePreviewRel", previewRel);
        manifest.put("satelliteZipRel", taskDir);
        manifest.put("satelliteRenderRel", previewRel);
        if (StringUtils.hasText(taskDir)) {
            manifest.put("taskDir", taskDir);
        }

        Map<String, Object> displayArtifacts = new LinkedHashMap<>();
        displayArtifacts.put("pdf", "analysis_report_rgb.pdf");
        displayArtifacts.put("thematic", List.of(
                "fertilizer_thematic_rgb.png",
                "agb_thematic_rgb.png",
                "pnc_thematic_rgb.png",
                "nni_thematic_rgb.png",
                "cluster_thematic_rgb.png"));
        manifest.put("displayArtifacts", displayArtifacts);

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
        }

        List<Map<String, Object>> services = extractMapServices(data);
        if (!services.isEmpty()) {
            manifest.put("mapServices", services);
            if (!(manifest.get("mapService") instanceof Map<?, ?>)) {
                manifest.put("mapService", services.get(0));
            }
        }
        return manifest;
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

    private static String asString(Object v) {
        return v == null ? null : String.valueOf(v).trim();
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

    private static String joinRel(String taskDir, String fileName) {
        if (!StringUtils.hasText(taskDir)) {
            return fileName;
        }
        return taskDir.replace('\\', '/').replaceAll("/+$", "") + "/output/" + fileName;
    }

    private static String extractTaskDirFromOutputDir(String outputDir) {
        if (!StringUtils.hasText(outputDir)) {
            return null;
        }
        String norm = outputDir.replace('\\', '/').replaceAll("/+$", "");
        if (norm.endsWith("/output")) {
            norm = norm.substring(0, norm.length() - "/output".length());
        }
        int slash = norm.lastIndexOf('/');
        return slash >= 0 ? norm.substring(slash + 1) : norm;
    }
}
