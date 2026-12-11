package com.smartrice.gis.service.prescription;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.models.enums.PrescriptionAlgorithmModeEnum;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Best-effort 调用算法侧删除 run：
 * RGB 正式路径 {@code DELETE /runs/{runId}}；卫星等仍用 {@code DELETE /api/runs/{runId}}。
 */
@Slf4j
public final class PrescriptionAlgorithmRunCleanupHelper {

    private static final Duration TIMEOUT = Duration.ofSeconds(45);
    private static final Pattern SNOWFLAKE_ID = Pattern.compile("^\\d{10,}$");
    private static final String[] KNOWN_PREFIXES = {"satellite_", "rgb_", "uav_"};

    private PrescriptionAlgorithmRunCleanupHelper() {
    }

    public static CleanupSummary deleteAlgorithmRunBestEffort(WebClient satelliteWebClient,
                                                              WebClient rgbWebClient,
                                                              String algorithmMode,
                                                              String algorithmTaskId,
                                                              String artifactManifestJson,
                                                              String resultJson,
                                                              ObjectMapper objectMapper,
                                                              Long taskId) {
        return deleteAlgorithmRunBestEffort(
                satelliteWebClient,
                rgbWebClient,
                algorithmMode,
                algorithmTaskId,
                null,
                artifactManifestJson,
                resultJson,
                objectMapper,
                taskId);
    }

    public static CleanupSummary deleteAlgorithmRunBestEffort(WebClient satelliteWebClient,
                                                              WebClient rgbWebClient,
                                                              String algorithmMode,
                                                              String algorithmTaskId,
                                                              String algorithmRunId,
                                                              String artifactManifestJson,
                                                              String resultJson,
                                                              ObjectMapper objectMapper,
                                                              Long taskId) {
        CleanupSummary summary = new CleanupSummary();
        List<String> candidates = resolveRunIdCandidates(
                algorithmRunId, algorithmTaskId, artifactManifestJson, resultJson, objectMapper);
        summary.candidates.addAll(candidates);
        if (candidates.isEmpty()) {
            log.info("处方任务算法 run 清理跳过：未解析到 runId taskId={} mode={}", taskId, algorithmMode);
            return summary;
        }

        WebClient client = resolveClient(algorithmMode, satelliteWebClient, rgbWebClient);
        if (client == null) {
            log.info("处方任务算法 run 清理跳过：模式无 WebClient taskId={} mode={}", taskId, algorithmMode);
            summary.skipped = "no_web_client_for_mode";
            return summary;
        }

        for (String runId : candidates) {
            String deletePath = resolveDeletePath(algorithmMode);
            try {
                Map<String, Object> body = client.delete()
                        .uri(deletePath, runId)
                        .retrieve()
                        .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                        })
                        .block(TIMEOUT);
                summary.deletedRunIds.add(runId);
                log.info("处方任务算法 run 已删除 taskId={} mode={} runId={} respKeys={}",
                        taskId, algorithmMode, runId, body == null ? List.of() : body.keySet());
                // 任一候选成功即止，避免对同一资源重复删
                break;
            } catch (WebClientResponseException e) {
                int status = e.getStatusCode().value();
                // 404：该候选不是有效 run，继续试下一个（勿把 publishId 的 404 当成整次清理完成）
                if (status == 404) {
                    log.info("处方任务算法 run 候选不存在，继续下一候选 taskId={} mode={} runId={}",
                            taskId, algorithmMode, runId);
                    continue;
                }
                // 405：端点未暴露
                summary.failedRunIds.add(runId);
                log.warn("operation=ALGORITHM_RUN_DELETE outcome=DOWNSTREAM_REJECTED taskId={} mode={} runId={} status={}",
                        taskId, algorithmMode, runId, status);
            } catch (Exception e) {
                summary.failedRunIds.add(runId);
                log.warn("operation=ALGORITHM_RUN_DELETE outcome=FAILED taskId={} mode={} runId={} errorClass={}",
                        taskId, algorithmMode, runId, e.getClass().getSimpleName());
            }
        }
        // 全部候选都 404：视为幂等已清理
        if (summary.deletedRunIds.isEmpty() && summary.failedRunIds.isEmpty() && !candidates.isEmpty()) {
            summary.deletedRunIds.add(candidates.get(0));
            log.info("处方任务算法 run 全部候选 404（按已清理） taskId={} mode={} candidates={}",
                    taskId, algorithmMode, candidates);
        }

        log.info("处方任务算法 run 清理汇总 taskId={} mode={} candidates={} deleted={} failed={} skipped={}",
                taskId,
                algorithmMode,
                summary.candidates,
                summary.deletedRunIds,
                summary.failedRunIds,
                summary.skipped);
        return summary;
    }

    public static List<String> resolveRunIdCandidates(String algorithmTaskId,
                                               String artifactManifestJson,
                                               String resultJson,
                                               ObjectMapper objectMapper) {
        return resolveRunIdCandidates(null, algorithmTaskId, artifactManifestJson, resultJson, objectMapper);
    }

    public static List<String> resolveRunIdCandidates(String algorithmRunId,
                                               String algorithmTaskId,
                                               String artifactManifestJson,
                                               String resultJson,
                                               ObjectMapper objectMapper) {
        Set<String> ids = new LinkedHashSet<>();
        addIfRunId(ids, algorithmRunId);
        Map<String, Object> manifest = readJsonMap(artifactManifestJson, objectMapper);
        if (manifest != null) {
            addIfRunId(ids, manifest.get("algorithmRunId"));
            addIfRunId(ids, manifest.get("runId"));
            addIfRunId(ids, manifest.get("run_id"));
            Object mapService = manifest.get("mapService");
            if (mapService instanceof Map<?, ?> ms) {
                addIfRunId(ids, ms.get("runId"));
                addIfRunId(ids, ms.get("run_id"));
                // 注意：publishId 是 alg_*_map_publish 主键，不是 analysis run_id，禁止当作 DELETE /runs/{id}
            }
        }
        Map<String, Object> result = readJsonMap(resultJson, objectMapper);
        if (result != null) {
            addIfRunId(ids, result.get("runId"));
            addIfRunId(ids, result.get("run_id"));
            Object mapService = result.get("mapService");
            if (mapService == null) {
                mapService = result.get("map_service");
            }
            if (mapService instanceof Map<?, ?> ms) {
                addIfRunId(ids, ms.get("runId"));
                addIfRunId(ids, ms.get("run_id"));
            }
        }
        // algorithmTaskId 多为 progress UUID；仅当本身是雪花数字时才可作为 runId
        addIfRunId(ids, algorithmTaskId);
        return new ArrayList<>(ids);
    }

    private static String resolveDeletePath(String algorithmMode) {
        if (PrescriptionAlgorithmModeEnum.RGB.getCode().equals(algorithmMode)) {
            return "/runs/{runId}";
        }
        return "/api/runs/{runId}";
    }

    private static WebClient resolveClient(String algorithmMode,
                                           WebClient satelliteWebClient,
                                           WebClient rgbWebClient) {
        if (PrescriptionAlgorithmModeEnum.RGB.getCode().equals(algorithmMode)) {
            return rgbWebClient;
        }
        if (PrescriptionAlgorithmModeEnum.SATELLITE.getCode().equals(algorithmMode)
                || !StringUtils.hasText(algorithmMode)) {
            return satelliteWebClient;
        }
        // UAV 等未接入删除编排时不调错端点
        return null;
    }

    private static void addIfRunId(Set<String> ids, Object raw) {
        String normalized = normalizeRunId(raw);
        if (normalized != null) {
            ids.add(normalized);
        }
    }

    static String normalizeRunId(Object raw) {
        if (raw == null) {
            return null;
        }
        String text = String.valueOf(raw).trim();
        if (!StringUtils.hasText(text) || "null".equalsIgnoreCase(text)) {
            return null;
        }
        for (String prefix : KNOWN_PREFIXES) {
            if (text.regionMatches(true, 0, prefix, 0, prefix.length())) {
                text = text.substring(prefix.length()).trim();
                break;
            }
        }
        if (!SNOWFLAKE_ID.matcher(text).matches()) {
            return null;
        }
        return text;
    }

    private static Map<String, Object> readJsonMap(String json, ObjectMapper objectMapper) {
        if (!StringUtils.hasText(json) || objectMapper == null) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (Exception e) {
            return null;
        }
    }

    public static final class CleanupSummary {
        public final List<String> candidates = new ArrayList<>();
        public final List<String> deletedRunIds = new ArrayList<>();
        public final List<String> failedRunIds = new ArrayList<>();
        public String skipped;

        public boolean hasFailures() {
            return !failedRunIds.isEmpty();
        }
    }
}
