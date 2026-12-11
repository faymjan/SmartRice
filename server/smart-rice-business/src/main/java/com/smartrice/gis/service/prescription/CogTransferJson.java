package com.smartrice.gis.service.prescription;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.LinkedHashMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * busi_prescription_task.cog_transfer JSONB 读写助手（T1：替代 tb_cog_transfer_task 主写）。
 */
public final class CogTransferJson {

    public static final String STATUS_PENDING = "pending";
    public static final String STATUS_REGISTERING = "registering";
    public static final String STATUS_INDETERMINATE = "registration_indeterminate";
    public static final String STATUS_RUNNING = "running";
    public static final String STATUS_SUCCESS = "success";
    public static final String STATUS_FAILED = "failed";

    private CogTransferJson() {
    }

    public static Map<String, Object> parse(ObjectMapper mapper, String raw) {
        if (!StringUtils.hasText(raw) || "{}".equals(raw.trim())) {
            return new LinkedHashMap<>();
        }
        try {
            Map<String, Object> map = mapper.readValue(raw, new TypeReference<Map<String, Object>>() {
            });
            return map == null ? new LinkedHashMap<>() : new LinkedHashMap<>(map);
        } catch (Exception e) {
            return new LinkedHashMap<>();
        }
    }

    public static String write(ObjectMapper mapper, Map<String, Object> map) {
        try {
            return mapper.writeValueAsString(map == null ? Map.of() : map);
        } catch (Exception e) {
            return "{}";
        }
    }

    public static String statusOf(Map<String, Object> map) {
        if (map == null || map.isEmpty()) {
            return null;
        }
        Object s = map.get("status");
        return s == null ? null : String.valueOf(s);
    }

    public static boolean isEmpty(Map<String, Object> map) {
        return map == null || map.isEmpty() || !StringUtils.hasText(statusOf(map));
    }

    public static void touchUpdate(Map<String, Object> map) {
        map.put("updateTime", new Date().getTime());
    }

    /** Preserve the superseded task identity before controlled retry/recovery. */
    public static void recordSuperseded(Map<String, Object> map, String reason, long at) {
        if (map == null) return;
        boolean hasTaskId = map.get("cogTaskId") != null &&
                StringUtils.hasText(String.valueOf(map.get("cogTaskId")));
        boolean hasClaimId = map.get("claimId") != null &&
                StringUtils.hasText(String.valueOf(map.get("claimId")));
        if (!hasTaskId && !hasClaimId) return;
        List<Map<String, Object>> history = new ArrayList<>();
        Object previous = map.get("attemptHistory");
        if (previous instanceof List<?> list) {
            for (Object item : list) {
                if (item instanceof Map<?, ?> row) {
                    Map<String, Object> copy = new LinkedHashMap<>();
                    row.forEach((key, value) -> copy.put(String.valueOf(key), value));
                    history.add(copy);
                }
            }
        }
        Map<String, Object> attempt = new LinkedHashMap<>();
        attempt.put("cogTaskId", map.get("cogTaskId"));
        attempt.put("claimId", map.get("claimId"));
        attempt.put("status", map.get("status"));
        attempt.put("sourceFingerprint", map.get("sourceFingerprint"));
        attempt.put("cogPath", map.get("cogPath"));
        attempt.put("fileRole", map.get("fileRole"));
        attempt.put("cogPurpose", map.get("cogPurpose"));
        attempt.put("supersededReason", reason);
        attempt.put("supersededAt", at);
        history.add(attempt);
        map.put("attemptHistory", history);
    }
}
