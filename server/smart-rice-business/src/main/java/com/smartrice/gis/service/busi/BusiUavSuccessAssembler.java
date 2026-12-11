package com.smartrice.gis.service.busi;

import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 从 UAV 算法 succeeded payload.result 组装 busi artifactManifest / resultSummary。
 * 产物文件名与 RGB 共用（fertilizer_rgb.tif 等）。
 */
public final class BusiUavSuccessAssembler {

    private BusiUavSuccessAssembler() {
    }

    public static Map<String, Object> buildResultSummary(Map<String, Object> data) {
        Map<String, Object> summary = BusiRgbSuccessAssembler.buildResultSummary(data);
        copyIfPresent(data, summary, "uploadMode");
        copyIfPresent(data, summary, "upload_mode");
        return summary;
    }

    public static Map<String, Object> buildArtifactManifest(Long taskId, Map<String, Object> data) {
        Map<String, Object> manifest = BusiRgbSuccessAssembler.buildArtifactManifest(taskId, data);
        Object uploadMode = data.get("uploadMode");
        if (uploadMode == null) {
            uploadMode = data.get("upload_mode");
        }
        if (uploadMode != null && StringUtils.hasText(String.valueOf(uploadMode))) {
            manifest.put("uploadMode", String.valueOf(uploadMode).trim());
        }

        List<String> thematic = resolveThematicFiles(data);
        String pdfName = resolvePdfFile(data);
        Map<String, Object> displayArtifacts = new LinkedHashMap<>();
        displayArtifacts.put("pdf", pdfName);
        displayArtifacts.put("thematic", thematic);
        manifest.put("displayArtifacts", displayArtifacts);
        if (!thematic.isEmpty()) {
            manifest.put("thematicAvailable", thematic);
        } else {
            manifest.remove("thematicAvailable");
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

    private static String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private static void copyIfPresent(Map<String, Object> source, Map<String, Object> target, String key) {
        Object v = source.get(key);
        if (v != null) {
            target.put(key, v);
        }
    }
}
