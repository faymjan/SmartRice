package com.smartrice.gis.service.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import org.springframework.util.StringUtils;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 删除入队前快照：任务行物理删除后仍可异步清理。
 */
public final class BusiTaskCleanupSnapshotBuilder {

    private BusiTaskCleanupSnapshotBuilder() {
    }

    public static Map<String, Object> build(BusiPrescriptionTask entity, String uploadTempDir) {
        Map<String, Object> snap = new LinkedHashMap<>();
        if (entity == null) {
            return snap;
        }
        snap.put("taskId", entity.getId() == null ? null : String.valueOf(entity.getId()));
        snap.put("algorithmMode", nullToEmpty(entity.getAlgorithmMode()));
        snap.put("uploadTempDir", nullToEmpty(uploadTempDir));
        if (StringUtils.hasText(uploadTempDir) && entity.getId() != null) {
            snap.put("taskHome", BusiPrescriptionArtifactPaths.taskHome(uploadTempDir, entity.getId()).toString());
        }
        snap.put("algorithmRunId",
                entity.getAlgorithmRunId() == null ? null : String.valueOf(entity.getAlgorithmRunId()));
        snap.put("algorithmTaskId", nullToEmpty(entity.getAlgorithmTaskId()));
        snap.put("artifactManifest", nullToEmpty(entity.getArtifactManifest()));
        snap.put("resultJson", nullToEmpty(entity.getResultJson()));
        snap.put("zipPackage", nullToEmpty(entity.getZipPackage()));
        snap.put("archiveManifest", nullToEmpty(entity.getArchiveManifest()));
        snap.put("cogTransfer", nullToEmpty(entity.getCogTransfer()));
        return snap;
    }

    public static String toJson(ObjectMapper objectMapper, Map<String, Object> snap) {
        if (objectMapper == null || snap == null) {
            return "{}";
        }
        try {
            return objectMapper.writeValueAsString(snap);
        } catch (Exception e) {
            return "{}";
        }
    }

    public static BusiPrescriptionTask toTransientTask(ObjectMapper objectMapper, String snapshotJson) {
        Map<String, Object> snap = readMap(objectMapper, snapshotJson);
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        Object tid = snap.get("taskId");
        if (tid != null && StringUtils.hasText(String.valueOf(tid))) {
            try {
                task.setId(Long.valueOf(String.valueOf(tid).trim()));
            } catch (NumberFormatException ignored) {
                // leave null
            }
        }
        task.setAlgorithmMode(asText(snap.get("algorithmMode")));
        String runId = asText(snap.get("algorithmRunId"));
        if (StringUtils.hasText(runId)) {
            try {
                task.setAlgorithmRunId(Long.valueOf(runId.trim()));
            } catch (NumberFormatException ignored) {
                // leave null
            }
        }
        task.setAlgorithmTaskId(asText(snap.get("algorithmTaskId")));
        task.setArtifactManifest(asText(snap.get("artifactManifest")));
        task.setResultJson(asText(snap.get("resultJson")));
        task.setZipPackage(asText(snap.get("zipPackage")));
        task.setArchiveManifest(asText(snap.get("archiveManifest")));
        task.setCogTransfer(asText(snap.get("cogTransfer")));
        return task;
    }

    public static String uploadTempDirOf(ObjectMapper objectMapper, String snapshotJson) {
        Map<String, Object> snap = readMap(objectMapper, snapshotJson);
        return asText(snap.get("uploadTempDir"));
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> readMap(ObjectMapper objectMapper, String json) {
        if (!StringUtils.hasText(json) || objectMapper == null) {
            return Map.of();
        }
        try {
            Object raw = objectMapper.readValue(json, Object.class);
            if (raw instanceof Map<?, ?> map) {
                Map<String, Object> out = new LinkedHashMap<>();
                map.forEach((k, v) -> out.put(String.valueOf(k), v));
                return out;
            }
        } catch (Exception ignored) {
            // empty
        }
        return Map.of();
    }

    private static String asText(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    private static String nullToEmpty(String value) {
        return value == null ? "" : value;
    }
}
