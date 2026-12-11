package com.smartrice.gis.service.prescription;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.service.RustFsObjectService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 处方产物 RustFs 路径与清理（对齐种植规划 {@code planting-plan/{id}/result_plan.pdf}）。
 */
@Slf4j
public final class PrescriptionArtifactStorageHelper {

    public static final String PRESCRIPTION_TIF_OBJECT_KEY = "prescription/%d/prescription.tif";
    public static final String PREVIEW_TIF_OBJECT_KEY = "prescription/%d/preview.tif";
    public static final String DJI_ZIP_OBJECT_KEY = "prescription/%d/dji.zip";
    public static final String ANALYSIS_PDF_OBJECT_KEY = "prescription/%d/report.pdf";
    public static final String THEMATIC_OBJECT_KEY = "prescription/%d/thematic/%s.png";
    public static final String INPUT_TIF_OBJECT_KEY = "prescription/%d/input/image.tif";

    /** 展示向专题图：storageKey -> 文件名 */
    public static final Map<String, String> THEMATIC_STORAGE_NAMES = Map.of(
            "thematicFertilizer", "fertilizer",
            "thematicAgb", "agb",
            "thematicPnc", "pnc",
            "thematicNni", "nni",
            "thematicCluster", "cluster");

    private PrescriptionArtifactStorageHelper() {
    }

    public static String prescriptionTifKey(Long taskId) {
        return PRESCRIPTION_TIF_OBJECT_KEY.formatted(taskId);
    }

    public static String previewTifKey(Long taskId) {
        return PREVIEW_TIF_OBJECT_KEY.formatted(taskId);
    }

    public static String djiZipKey(Long taskId) {
        return DJI_ZIP_OBJECT_KEY.formatted(taskId);
    }

    public static String analysisPdfKey(Long taskId) {
        return ANALYSIS_PDF_OBJECT_KEY.formatted(taskId);
    }

    public static String thematicKey(Long taskId, String thematicName) {
        return THEMATIC_OBJECT_KEY.formatted(taskId, thematicName);
    }

    public static String inputTifKey(Long taskId) {
        return INPUT_TIF_OBJECT_KEY.formatted(taskId);
    }

    /**
     * 收集待删 objectKey：manifest 中凡带 objectKey 的条目（含 uploaded/failed/partial），
     * 并始终合并固定三件套兜底 key。
     */
    public static List<String> collectUploadedObjectKeys(String artifactManifestJson, ObjectMapper objectMapper) {
        return collectObjectKeys(artifactManifestJson, objectMapper, null);
    }

    public static List<String> collectObjectKeys(String artifactManifestJson,
                                                 ObjectMapper objectMapper,
                                                 Long taskId) {
        return collectObjectKeysFromJsonBlobs(objectMapper, taskId, artifactManifestJson);
    }

    /**
     * 从多个 JSON 附属字段收集 objectKey（zip_package / archive_manifest / cog_transfer 等），
     * 并合并固定兜底 key。
     */
    public static List<String> collectObjectKeysFromJsonBlobs(ObjectMapper objectMapper,
                                                              Long taskId,
                                                              String... jsonBlobs) {
        Set<String> keys = new LinkedHashSet<>();
        if (jsonBlobs != null) {
            for (String blob : jsonBlobs) {
                collectObjectKeysRecursive(readJsonValue(blob, objectMapper), keys);
            }
        }
        if (taskId != null) {
            keys.add(prescriptionTifKey(taskId));
            keys.add(previewTifKey(taskId));
            keys.add(djiZipKey(taskId));
            keys.add(analysisPdfKey(taskId));
            keys.add(inputTifKey(taskId));
            for (String name : List.of("fertilizer", "agb", "pnc", "nni", "cluster")) {
                keys.add(thematicKey(taskId, name));
            }
        }
        return new ArrayList<>(keys);
    }

    /**
     * Best-effort 删除产物对象，返回删除汇总（不抛异常）。
     */
    public static CleanupSummary deleteUploadedObjects(RustFsObjectService rustFsObjectService,
                                                       String artifactManifestJson,
                                                       ObjectMapper objectMapper,
                                                       Long taskId) {
        return deleteUploadedObjects(rustFsObjectService, objectMapper, taskId, artifactManifestJson);
    }

    public static CleanupSummary deleteUploadedObjects(RustFsObjectService rustFsObjectService,
                                                       ObjectMapper objectMapper,
                                                       Long taskId,
                                                       String... jsonBlobs) {
        List<String> keys = collectObjectKeysFromJsonBlobs(objectMapper, taskId, jsonBlobs);
        CleanupSummary summary = new CleanupSummary();
        if (rustFsObjectService == null) {
            log.info("处方任务产物 MinIO 跳过：RustFs 未注入 taskId={} keys={}", taskId, keys.size());
            summary.failedKeys.addAll(keys);
            return summary;
        }
        if (keys.isEmpty()) {
            log.info("处方任务产物 MinIO 无需删除 taskId={} keys=0", taskId);
            return summary;
        }
        for (String key : keys) {
            if (!StringUtils.hasText(key)) {
                continue;
            }
            try {
                rustFsObjectService.delete(key).join();
                summary.deletedKeys.add(key);
                log.info("operation=PRESCRIPTION_OBJECT_DELETE outcome=SUCCEEDED taskId={}", taskId);
            } catch (Exception e) {
                summary.failedKeys.add(key);
                log.warn("operation=PRESCRIPTION_OBJECT_DELETE outcome=FAILED taskId={} errorClass={}",
                        taskId, e.getClass().getSimpleName());
            }
        }
        log.info("operation=PRESCRIPTION_OBJECT_CLEANUP outcome=COMPLETED taskId={} deletedCount={} failedCount={}",
                taskId,
                summary.deletedKeys.size(),
                summary.failedKeys.size());
        return summary;
    }

    @SuppressWarnings("unchecked")
    private static void collectObjectKeysRecursive(Object node, Set<String> keys) {
        if (node == null) {
            return;
        }
        if (node instanceof Map<?, ?> map) {
            Object objectKey = map.get("objectKey");
            if (objectKey != null && StringUtils.hasText(String.valueOf(objectKey))) {
                keys.add(String.valueOf(objectKey).trim());
            }
            for (Object value : map.values()) {
                collectObjectKeysRecursive(value, keys);
            }
            return;
        }
        if (node instanceof List<?> list) {
            for (Object item : list) {
                collectObjectKeysRecursive(item, keys);
            }
        }
    }

    private static Object readJsonValue(String json, ObjectMapper objectMapper) {
        if (!StringUtils.hasText(json) || objectMapper == null) {
            return null;
        }
        try {
            return objectMapper.readValue(json, Object.class);
        } catch (Exception e) {
            return null;
        }
    }

    public static final class CleanupSummary {
        public final List<String> deletedKeys = new ArrayList<>();
        public final List<String> failedKeys = new ArrayList<>();

        public boolean hasFailures() {
            return !failedKeys.isEmpty();
        }
    }

    private static Map<String, Object> readJsonMap(String json, ObjectMapper objectMapper) {
        if (!StringUtils.hasText(json)) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (Exception e) {
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asObjectMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            return null;
        }
        Map<String, Object> result = new LinkedHashMap<>();
        map.forEach((k, v) -> result.put(String.valueOf(k), v));
        return result;
    }
}
