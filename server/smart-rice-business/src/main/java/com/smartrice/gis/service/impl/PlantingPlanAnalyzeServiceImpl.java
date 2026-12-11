package com.smartrice.gis.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.config.CultivationAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.enums.PlantingPlanStatusEnum;
import com.smartrice.gis.models.vo.PlantingPlanAnalyzeVO;
import com.smartrice.gis.models.vo.PlantingPlanVO;
import com.smartrice.gis.service.PlantingPlanAnalyzeService;
import com.smartrice.gis.service.PlantingPlanService;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.CultivationSoilEligibilityService;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.models.vo.SoilVariableEligibilityVO;
import com.smartrice.gis.mapper.PlantingPlanMapper;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.service.SpatialServiceAreaService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.List;
import java.util.ArrayList;
import java.time.Duration;
import java.time.Instant;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

@Slf4j
@Service
public class PlantingPlanAnalyzeServiceImpl implements PlantingPlanAnalyzeService {

    private static final String PDF_OBJECT_KEY_TEMPLATE = "planting-plan/%d/result_plan.pdf";

    @Resource
    private PlantingPlanService plantingPlanService;

    @Resource
    private CultivationAlgorithmConfig cultivationAlgorithmConfig;

    @Resource(name = "cultivationAlgorithmWebClient")
    private WebClient cultivationAlgorithmWebClient;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private CultivationSoilEligibilityService cultivationSoilEligibilityService;

    @Resource private PlantingPlanMapper plantingPlanMapper;
    @Resource private SpatialServiceAreaService spatialServiceAreaService;
    @Value("${rust-fs.client.bucket-name}@${rust-fs.client.endpoint}") private String storageNamespace;
    private static final String FIELD_BATCH_SCHEMA = "CULTIVATION_PARENT_REPORT_V1";
    private static final String LEGACY_FIELD_BATCH_SCHEMA = "CULTIVATION_PER_FIELD_V1";

    @Override
    @Transactional(rollbackFor = Exception.class)
    public PlantingPlanAnalyzeVO submitAnalyze(Long planId) {
        Instant executionStartedAt = Instant.now();
        TbPlantingPlan plan = requirePlan(planId);
        plantingPlanMapper.lockById(planId);
        plan = requirePlan(planId);
        if (!PlantingPlanStatusEnum.isAnalyzable(plan.getStatus())) {
            throw new BusinessException(400, "当前状态不可提交分析");
        }
        // Gate A (authorization) is completed by requirePlan. Gate B is
        // cultivation-specific: real Field + Shanghai location + soil readiness.
        List<CultivationSoilEligibilityVO> allSoil = cultivationSoilEligibilityService.requireAllReady(plan);
        if (allSoil.isEmpty()) throw new BusinessException(422, "栽培处方必须至少绑定一个真实田块");
        if (allSoil.size() > 1) return submitFieldBatch(plan, allSoil, executionStartedAt);
        CultivationSoilEligibilityVO soilEligibility = allSoil.get(0);
        plan.setSoilEligibilityStatus(soilEligibility.getStatus());
        try { plan.setSoilEligibilitySnapshot(objectMapper.writeValueAsString(soilEligibility)); }
        catch (Exception e) { throw new BusinessException(500, "土壤 eligibility 快照保存失败"); }
        plantingPlanService.updateById(plan);
        Map<String, Object> payload = buildAlgorithmPayload(plan);
        attachFieldIdentity(payload, requireFieldLocations(plan, allSoil).get(0));
        attachSoilPayload(payload, soilEligibility);
        plantingPlanMapper.clearAnalysisOutputs(planId);
        Map<String, Object> resp = postJson("/analyze", payload);
        String taskId = extractTaskId(resp);
        if (!StringUtils.hasText(taskId)) {
            throw new BusinessException(502, "栽培算法未返回 task_id");
        }
        log.info("种植方案分析任务已提交, planId={} taskId={}", planId, taskId);
        plan.setStatus(PlantingPlanStatusEnum.RUNNING.getCode());
        plan.setAlgorithmTaskId(taskId);
        plan.setAlgorithmReportId(null);
        plan.setPdfObjectKey(null);
        plan.setExecutionStorageNamespace(storageNamespace);
        plan.setResultSummary(null);
        plan.setResultJson(null);
        plan.setErrorMessage(null);
        plan.setAnalyzeStartTime(new Date());
        plan.setAnalyzeEndTime(null);
        plan.setUpdateTime(new Date());
        plantingPlanService.updateById(plan);

        PlantingPlanAnalyzeVO vo = new PlantingPlanAnalyzeVO();
        vo.setPlanId(planId);
        vo.setTaskId(taskId);
        vo.setStatus(PlantingPlanStatusEnum.RUNNING.getCode());
        return vo;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public PlantingPlanVO syncProgress(Long planId) {
        requirePlan(planId);
        return syncProgressCore(planId);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public PlantingPlanVO syncProgressInternal(Long planId) {
        return syncProgressCore(planId);
    }

    private PlantingPlanVO syncProgressCore(Long planId) {
        TbPlantingPlan plan = plantingPlanService.getById(planId);
        if (plan == null) throw new BusinessException(404, "种植方案不存在");
        plantingPlanMapper.lockById(planId);
        plan = plantingPlanService.getById(planId);
        if (plan == null) throw new BusinessException(404, "种植方案不存在");
        if (!PlantingPlanStatusEnum.RUNNING.getCode().equals(plan.getStatus())) {
            return progressView(plan, readFieldBatch(plan), null, null);
        }
        requireCurrentStorageNamespace(plan);
        Map<String, Object> batch = readFieldBatch(plan);
        if (batch != null) {
            try {
                return syncFieldBatch(plan, batch);
            } catch (Exception e) {
                failBatchProgress(plan, batch, e);
                return progressView(plan, batch, null, plan.getErrorMessage());
            }
        }
        if (!StringUtils.hasText(plan.getAlgorithmTaskId())) {
            handleFailed(plan, Map.of("error", "持久化任务 identity 缺失，已停止推进"));
            return progressView(plan, null, 0, plan.getErrorMessage());
        }
        if (deadlineExceeded(plan.getAnalyzeStartTime())) {
            handleFailed(plan, Map.of("error", "栽培算法任务超过有界等待时间"));
            return progressView(plan, null, 0, plan.getErrorMessage());
        }

        Map<String, Object> resp;
        try {
            resp = getJson("/progress/" + plan.getAlgorithmTaskId());
        } catch (TransientDependencyException e) {
            log.warn("栽培任务进度暂不可用，将在总期限内重试 planId={} taskId={} reason={}",
                    plan.getId(), plan.getAlgorithmTaskId(), safeMessage(e));
            return progressView(plan, null, 0, "算法服务暂不可用，后台将在有界期限内自动重试");
        } catch (Exception e) {
            handleFailed(plan, Map.of("error", "栽培任务推进失败: " + safeMessage(e)));
            return progressView(plan, null, 0, plan.getErrorMessage());
        }
        Map<String, Object> data = extractData(resp);
        String status = asString(data.get("status"));
        Integer progress = asInteger(data.get("progress"));
        if (progress == null) {
            progress = asInteger(data.get("pct"));
        }
        if ("SUCCESS".equalsIgnoreCase(status)) {
            handleSuccess(plan, data);
            return progressView(plan, null, 100, "父级处方报告已生成");
        }
        if ("FAILED".equalsIgnoreCase(status)) {
            handleFailed(plan, data);
            return progressView(plan, null, progress, asString(data.get("message")));
        }
        if (!"RUNNING".equalsIgnoreCase(status) && !"PENDING".equalsIgnoreCase(status)) {
            handleFailed(plan, Map.of("error", "栽培算法返回了无效任务状态"));
            return progressView(plan, null, progress, plan.getErrorMessage());
        }
        return progressView(plan, null, progress, asString(data.get("message")));
    }

    @SuppressWarnings("unchecked")
    private void failBatchProgress(TbPlantingPlan plan, Map<String, Object> batch, Exception error) {
        List<Map<String, Object>> fields = (List<Map<String, Object>>) batch.getOrDefault("fields", List.of());
        Map<String, Object> active = fields.stream()
                .filter(field -> "RUNNING".equals(field.get("status")))
                .findFirst().orElse(null);
        String reason = safeMessage(error);
        if (active != null) {
            active.put("status", "FAILED");
            active.put("error", reason);
        }
        batch.put("reportStatus", "FAILED");
        batch.put("reportError", reason);
        plan.setStatus(PlantingPlanStatusEnum.FAILED.getCode());
        plan.setAnalyzeEndTime(new Date());
        plan.setErrorMessage("田块 " + (active == null ? "unknown" : active.get("fieldId")) + ": " + reason);
        persistFieldBatch(plan, batch, fields);
    }

    private String safeMessage(Exception error) {
        return StringUtils.hasText(error.getMessage()) ? error.getMessage() : error.getClass().getSimpleName();
    }

    @Override
    public PresignedUrlResult getPdfPresignedUrl(Long planId) {
        TbPlantingPlan plan = requirePlan(planId);
        if (!StringUtils.hasText(plan.getPdfObjectKey())) {
            throw new BusinessException(404, "暂无可下载的 PDF 报告");
        }
        requireCurrentStorageNamespace(plan);
        requirePdfObjectAvailable(planId, plan.getPdfObjectKey());
        return rustFsObjectService.presignDownload(plan.getPdfObjectKey(), null);
    }

    @Override
    public byte[] downloadPdf(Long planId) {
        TbPlantingPlan plan = requirePlan(planId);
        if (StringUtils.hasText(plan.getPdfObjectKey())) {
            try (java.io.InputStream in = rustFsObjectService.download(plan.getPdfObjectKey()).join()) {
                return in.readAllBytes();
            } catch (Exception e) {
                log.warn("operation=CULTIVATION_PDF_OBJECT_DOWNLOAD outcome=FALLBACK_RUNTIME planId={} errorClass={}",
                        planId, e.getClass().getSimpleName());
            }
        }
        if (readFieldBatch(plan) != null || !StringUtils.hasText(plan.getAlgorithmReportId())) {
            throw new BusinessException(404, "暂无可下载的 PDF 报告");
        }
        return getBytes("/download/pdf/" + plan.getAlgorithmReportId());
    }

    @Override
    public Map<String, Object> downloadJson(Long planId) {
        TbPlantingPlan plan = requirePlan(planId);
        if (StringUtils.hasText(plan.getResultJson())) {
            try {
                return objectMapper.readValue(plan.getResultJson(), new TypeReference<>() {
                });
            } catch (Exception ignored) {
                // fallback to remote download
            }
        }
        if (!StringUtils.hasText(plan.getAlgorithmReportId())) {
            throw new BusinessException(404, "暂无可下载的 JSON 结果");
        }
        Map<String, Object> remote = getJsonMap("/download/json/" + plan.getAlgorithmReportId());
        return remote == null ? Collections.emptyMap() : remote;
    }

    private void handleSuccess(TbPlantingPlan plan, Map<String, Object> data) {
        // Submission already performed the all-or-none eligibility gate and froze
        // its provenance snapshot. Completion can be advanced by the scheduler,
        // which deliberately has no request-bound Sa-Token context. Re-running
        // authorization/eligibility here both violates that boundary and can turn
        // a valid submitted task into a permanently browser-poll-driven task.
        String reportId = asString(data.get("report_id"));
        plan.setAlgorithmReportId(reportId);
        try {
            if (!StringUtils.hasText(reportId)) throw new BusinessException(502, "栽培报告 identity 缺失");
            Map<String, Object> resultJson = getJsonMap("/download/json/" + reportId);
            if (resultJson == null || resultJson.isEmpty()) throw new BusinessException(502, "栽培 JSON 结果为空");
            try {
                plan.setResultJson(objectMapper.writeValueAsString(resultJson));
            } catch (Exception e) {
                throw new BusinessException(500, "栽培 JSON 结果保存失败");
            }
            plan.setResultSummary(json(buildResultSummary(resultJson)));
            uploadPdfToMinio(plan, reportId);
            plan.setStatus(PlantingPlanStatusEnum.SUCCESS.getCode());
            plan.setAnalyzeEndTime(new Date());
            plan.setErrorMessage(null);
        } catch (TransientDependencyException e) {
            // A canonical SUCCESS can precede result/report availability. Keep the
            // persisted parent RUNNING so the backend scheduler retries without a
            // browser, bounded by analyzeStartTime/pollMaxWaitMs.
            plan.setStatus(PlantingPlanStatusEnum.RUNNING.getCode());
            plan.setAnalyzeEndTime(null);
            plan.setErrorMessage(null);
            log.warn("最终处方暂不可用，将自动重试 planId={} reportId={} reason={}",
                    plan.getId(), reportId, safeMessage(e));
        } catch (Exception e) {
            plan.setStatus(PlantingPlanStatusEnum.FAILED.getCode());
            plan.setAnalyzeEndTime(new Date());
            plan.setErrorMessage("最终处方报告生成失败: " + e.getMessage());
        }
        plan.setUpdateTime(new Date());
        plantingPlanService.updateById(plan);
    }

    /** All field inputs are validated and frozen BEFORE the first remote submission. */
    private PlantingPlanAnalyzeVO submitFieldBatch(TbPlantingPlan plan,
                                                  List<CultivationSoilEligibilityVO> allSoil,
                                                  Instant executionStartedAt) {
        List<SoilFieldCentroidDTO> locations = requireFieldLocations(plan, allSoil);
        List<Map<String, Object>> fields = new ArrayList<>();
        for (CultivationSoilEligibilityVO soil : allSoil) {
            SoilFieldCentroidDTO location = locations.stream()
                    .filter(f -> f.getId().equals(soil.getFieldId())).findFirst().orElseThrow();
            Map<String, Object> payload = buildAlgorithmPayload(plan);
            attachFieldIdentity(payload, location);
            attachSoilPayload(payload, soil);
            Map<String, Object> field = new LinkedHashMap<>();
            field.put("fieldId", soil.getFieldId().toString());
            field.put("fieldName", location.getName());
            field.put("status", "PENDING");
            field.put("inputPayload", payload);
            field.put("inputFingerprint", inputFingerprint(payload));
            field.put("attempt", 0);
            field.put("attempts", new ArrayList<Map<String, Object>>());
            field.put("soilEligibility", soil);
            fields.add(field);
        }
        Map<String, Object> batch = new LinkedHashMap<>();
        batch.put("schema", FIELD_BATCH_SCHEMA);
        batch.put("planId", plan.getId().toString());
        batch.put("createdAt", Instant.now().toString());
        batch.put("startTs", executionStartedAt.toString());
        Instant preflightDoneAt = Instant.now();
        batch.put("preflightDoneTs", preflightDoneAt.toString());
        batch.put("reportStatus", "PENDING");
        batch.put("maxConcurrency", childMaxConcurrency());
        batch.put("metrics", new LinkedHashMap<String, Object>());
        metric(batch, "preflightMs", Duration.between(executionStartedAt, preflightDoneAt).toMillis());
        batch.put("fields", fields);
        plan.setSoilEligibilityStatus("READY_ALL_FIELDS");
        plan.setSoilEligibilitySnapshot(json(Map.of("fields", allSoil)));
        plan.setStatus(PlantingPlanStatusEnum.RUNNING.getCode());
        plan.setAlgorithmTaskId(null);
        plan.setAlgorithmReportId(null);
        plan.setPdfObjectKey(null);
        plan.setExecutionStorageNamespace(storageNamespace);
        plan.setErrorMessage(null);
        plan.setAnalyzeStartTime(new Date());
        plan.setAnalyzeEndTime(null);
        // A remote failure is persisted, never rolled back into an apparently unsubmitted plan.
        plantingPlanMapper.clearAnalysisOutputs(plan.getId());
        try {
            // One dependency/identity gate per parent batch. Per-child submission
            // reuses the already-validated adapter session and remains fail-closed.
            ensureCultivationHealthy();
            dispatchAvailableFields(plan, batch, fields);
            if (fields.stream().anyMatch(field -> "FAILED".equals(field.get("status")))
                    && fields.stream().noneMatch(field -> "RUNNING".equals(field.get("status")))) {
                Map<String, Object> failedField = fields.stream()
                        .filter(field -> "FAILED".equals(field.get("status"))).findFirst().orElse(null);
                completeFailedBatch(plan, batch, fields, failedField);
            }
        } catch (Exception e) {
            Map<String, Object> first = fields.get(0);
            first.put("status", "FAILED");
            first.put("error", safeMessage(e));
            completeFailedBatch(plan, batch, fields, first);
        }
        persistFieldBatch(plan, batch, fields);
        PlantingPlanAnalyzeVO vo = new PlantingPlanAnalyzeVO();
        vo.setPlanId(plan.getId());
        vo.setTaskId(plan.getAlgorithmTaskId());
        vo.setStatus(plan.getStatus());
        return vo;
    }

    private List<SoilFieldCentroidDTO> requireFieldLocations(TbPlantingPlan plan,
                                                           List<CultivationSoilEligibilityVO> allSoil) {
        List<Long> ids = allSoil.stream().map(CultivationSoilEligibilityVO::getFieldId).toList();
        List<SoilFieldCentroidDTO> rows = plantingPlanMapper.selectFieldCentroidsByIds(
                plan.getFarmId(), spatialServiceAreaService.code(), ids);
        if (ids.stream().distinct().count() != ids.size() || rows.size() != ids.size()
                || rows.stream().anyMatch(r -> !ids.contains(r.getId())
                || r.getCenterLng() == null || r.getCenterLat() == null)) {
            throw new BusinessException(422, "批量预检未全部通过，整批不提交: field coordinates/identity");
        }
        return rows;
    }

    private void attachFieldIdentity(Map<String, Object> payload, SoilFieldCentroidDTO field) {
        String name = StringUtils.hasText(field.getName()) ? field.getName() : "田块 " + field.getId();
        payload.put("fieldId", field.getId().toString());
        payload.put("fieldName", name);
        payload.put("decisionField", name);
        payload.put("longitude", field.getCenterLng().doubleValue());
        payload.put("latitude", field.getCenterLat().doubleValue());
    }

    private boolean dispatchField(TbPlantingPlan plan, Map<String, Object> field) {
        if (recoveryDeadlineExceeded(field)) {
            field.put("status", "FAILED");
            field.put("error", "田块任务恢复超过有界期限");
            return false;
        }
        verifyFrozenInput(field);
        Instant childStartedAt = Instant.now();
        field.put("parentTaskId", plan.getId().toString());
        field.put("tChildStart", childStartedAt.toString());
        field.put("tAnalyzeRequestStart", Instant.now().toString());
        long started = System.nanoTime();
        try {
            Map<String, Object> submitted = extractData(postJsonWithoutHealth("/analyze", asMap(field.get("inputPayload"))));
            field.put("tAnalyzeResponse", Instant.now().toString());
            String taskId = asString(submitted.get("task_id"));
            if (!StringUtils.hasText(taskId)) throw new BusinessException(502, "栽培算法未返回 task_id");
            field.put("taskId", taskId);
            field.put("canonicalExecution", submitted.get("canonical_execution"));
            Map<String, Object> identity = asMap(submitted.get("canonical_execution"));
            if (identity == null || !StringUtils.hasText(asString(identity.get("source_commit")))
                    || !StringUtils.hasText(asString(identity.get("contract_fingerprint")))
                    || !StringUtils.hasText(asString(identity.get("runtime_instance_id"))))
                throw new BusinessException(502, "田块任务 source identity 缺失");
            int attempt = currentAttempt(field) + 1;
            field.put("attempt", attempt);
            field.put("status", "RUNNING");
            String acceptedAt = Instant.now().toString();
            field.put("acceptedAt", acceptedAt);
            field.put("submittedAt", acceptedAt);
            recordAcceptedAttempt(field, attempt, taskId, acceptedAt, identity);
            if (attempt > 1 && field.get("recoveryDetectedAt") != null) {
                field.put("recoveryAcceptedAt", acceptedAt);
            }
            metric(field, "analyzeMs", elapsedMs(started));
            if (plan.getAlgorithmTaskId() == null) plan.setAlgorithmTaskId(taskId);
            return true;
        } catch (TransientDependencyException e) {
            field.put("tAnalyzeResponse", Instant.now().toString());
            metric(field, "analyzeMs", elapsedMs(started));
            addMetric(field, "transientSubmissionFailureCount", 1L);
            field.put("status", "PENDING");
            field.put("lastTransientError", safeMessage(e));
            field.put("lastTransientErrorAt", Instant.now().toString());
            log.warn("田块任务提交暂不可用，将在总期限内重试 parentTaskId={} fieldId={} reason={}",
                    plan.getId(), field.get("fieldId"), safeMessage(e));
            return false;
        } catch (Exception e) {
            field.put("tAnalyzeResponse", Instant.now().toString());
            metric(field, "analyzeMs", elapsedMs(started));
            field.put("status", "FAILED");
            field.put("error", safeMessage(e));
            return false;
        }
    }

    private void dispatchAvailableFields(TbPlantingPlan plan, Map<String, Object> batch,
                                         List<Map<String, Object>> fields) {
        int capacity = batchMaxConcurrency(batch) - (int) fields.stream()
                .filter(field -> "RUNNING".equals(field.get("status"))).count();
        for (Map<String, Object> field : fields) {
            if (capacity <= 0 || !"PENDING".equals(field.get("status"))) continue;
            if (!dispatchField(plan, field)) {
                if ("FAILED".equals(field.get("status"))) {
                    batch.put("failureReason", "田块 " + field.get("fieldId") + ": " + field.get("error"));
                }
                break;
            }
            capacity--;
        }
    }

    private int childMaxConcurrency() {
        return Math.max(1, Math.min(cultivationAlgorithmConfig.getChildMaxConcurrency(), 8));
    }

    private int batchMaxConcurrency(Map<String, Object> batch) {
        Integer frozen = asInteger(batch.get("maxConcurrency"));
        return frozen == null ? childMaxConcurrency() : Math.max(1, Math.min(frozen, 8));
    }

    @SuppressWarnings("unchecked")
    private PlantingPlanVO syncFieldBatch(TbPlantingPlan plan, Map<String, Object> batch) {
        List<Map<String, Object>> fields = (List<Map<String, Object>>) batch.get("fields");
        batch.put("schema", FIELD_BATCH_SCHEMA);
        fields.forEach(field -> field.remove("pdfObjectKey"));
        for (Map<String, Object> field : fields) {
            if (!"RUNNING".equals(field.get("status"))) continue;
            try {
                if (!StringUtils.hasText(asString(field.get("taskId")))) {
                    throw new BusinessException(502, "田块任务 identity 缺失");
                }
                if (deadlineExceeded(asString(field.get("submittedAt")))) {
                    throw new BusinessException(504, "田块任务超过有界等待时间");
                }
                long progressStarted = System.nanoTime();
                field.putIfAbsent("tFirstProgressPoll", Instant.now().toString());
                Map<String, Object> data = extractData(getJson("/progress/" + field.get("taskId")));
                addMetric(field, "progressWaitMs", elapsedMs(progressStarted));
                addMetric(field, "progressPollCount", 1L);
                field.put("lastProgressAt", Instant.now().toString());
                field.put("progress", data.get("progress") == null ? data.get("pct") : data.get("progress"));
                Map<String, Object> submittedIdentity = asMap(field.get("canonicalExecution"));
                Map<String, Object> currentIdentity = asMap(data.get("canonical_execution"));
                if (submittedIdentity == null || currentIdentity == null
                        || !Objects.equals(submittedIdentity.get("source_commit"), currentIdentity.get("source_commit"))
                        || !Objects.equals(submittedIdentity.get("contract_fingerprint"), currentIdentity.get("contract_fingerprint")))
                    throw new BusinessException(502, "田块任务 source identity 已变化");
                String status = asString(data.get("status"));
                boolean runtimeRestarted = !Objects.equals(submittedIdentity.get("runtime_instance_id"),
                        currentIdentity.get("runtime_instance_id"));
                if (runtimeRestarted && ("RUNNING".equalsIgnoreCase(status) || "PENDING".equalsIgnoreCase(status))) {
                    recoverLostChild(field, "CANONICAL_RUNTIME_RESTART");
                    continue;
                }
                if (runtimeRestarted && "SUCCESS".equalsIgnoreCase(status)) {
                    field.put("resultObservedAfterRuntimeRestart", true);
                }
                if ("FAILED".equalsIgnoreCase(status)) {
                    throw new BusinessException(502, asString(data.get("error")) == null
                            ? asString(data.get("message")) : asString(data.get("error")));
                } else if ("SUCCESS".equalsIgnoreCase(status)) {
                    Instant canonicalCompletedAt = Instant.now();
                    field.put("tCanonicalComplete", canonicalCompletedAt.toString());
                    metric(field, "canonicalWaitMs", durationMs(field.get("tAnalyzeResponse"), canonicalCompletedAt));
                    String reportId = asString(data.get("report_id"));
                    if (!StringUtils.hasText(reportId)) throw new BusinessException(502, "田块报告 identity 缺失");
                    if (fields.stream().anyMatch(other -> other != field && reportId.equals(other.get("reportId"))))
                        throw new BusinessException(502, "田块报告 identity 重复");
                    long jsonStarted = System.nanoTime();
                    field.put("tResultDownloadStart", Instant.now().toString());
                    Map<String, Object> result = getJsonMap("/download/json/" + reportId);
                    field.put("tResultDownloadDone", Instant.now().toString());
                    metric(field, "jsonDownloadMs", elapsedMs(jsonStarted));
                    if (result == null || result.isEmpty() || !reportId.equals(asString(result.get("report_id"))))
                        throw new BusinessException(502, "田块报告 identity 不匹配");
                    Map<String, Object> planRoot = resolvePlanRoot(result);
                    Map<String, Object> originalInput = asMap(planRoot.get("original_input"));
                    if (originalInput == null || !Objects.equals(asString(field.get("fieldId")), asString(originalInput.get("fieldId"))))
                        throw new BusinessException(502, "田块结果与 field identity 不匹配");
                    field.put("reportId", reportId);
                    field.put("resultJson", result);
                    field.put("resultSummary", buildResultSummary(result));
                    metric(field, "summaryDownloadMs", 0L);
                    metric(field, "pdfDownloadMs", 0L);
                    metric(field, "objectStorageUploadMs", 0L);
                    field.put("status", "SUCCESS");
                    finishCurrentAttempt(field, "SUCCESS", reportId, null);
                    Instant childCompletedAt = Instant.now();
                    if (field.get("recoveryDetectedAt") != null) {
                        metric(field, "recoveryTotalMs", durationMs(field.get("recoveryDetectedAt"), childCompletedAt));
                    }
                    field.put("completedAt", childCompletedAt.toString());
                    field.put("tChildComplete", childCompletedAt.toString());
                    metric(field, "childTotalMs", durationMs(field.get("tChildStart"), childCompletedAt));
                } else if (!"RUNNING".equalsIgnoreCase(status) && !"PENDING".equalsIgnoreCase(status)) {
                    throw new BusinessException(502, "栽培算法返回了无效田块任务状态");
                }
            } catch (MissingCanonicalTaskException e) {
                try {
                    recoverLostChild(field, "CANONICAL_TASK_MISSING");
                } catch (Exception recoveryError) {
                    field.put("status", "FAILED");
                    field.put("error", safeMessage(recoveryError));
                    finishCurrentAttempt(field, "FAILED", null, safeMessage(recoveryError));
                    batch.put("failureReason", "田块 " + field.get("fieldId") + ": " + field.get("error"));
                }
            } catch (TransientDependencyException e) {
                addMetric(field, "transientFailureCount", 1L);
                field.put("lastTransientError", safeMessage(e));
                field.put("lastTransientErrorAt", Instant.now().toString());
                log.warn("田块任务暂不可用，将在总期限内重试 parentTaskId={} fieldId={} childTaskId={} reason={}",
                        plan.getId(), field.get("fieldId"), field.get("taskId"), safeMessage(e));
            } catch (Exception e) {
                field.put("status", "FAILED");
                field.put("error", safeMessage(e));
                finishCurrentAttempt(field, "FAILED", null, safeMessage(e));
                batch.put("failureReason", "田块 " + field.get("fieldId") + ": " + field.get("error"));
            }
        }
        boolean failed = fields.stream().anyMatch(field -> "FAILED".equals(field.get("status")));
        if (failed) {
            fields.stream().filter(field -> "PENDING".equals(field.get("status")))
                    .forEach(field -> field.put("status", "NOT_SUBMITTED"));
            if (fields.stream().noneMatch(field -> "RUNNING".equals(field.get("status")))) {
                Map<String, Object> failedField = fields.stream().filter(field -> "FAILED".equals(field.get("status")))
                        .findFirst().orElse(null);
                completeFailedBatch(plan, batch, fields, failedField);
            }
        } else if (PlantingPlanStatusEnum.RUNNING.getCode().equals(plan.getStatus())) {
            dispatchAvailableFields(plan, batch, fields);
            if (fields.stream().allMatch(f -> "SUCCESS".equals(f.get("status")))) {
                if (deadlineExceeded(plan.getAnalyzeStartTime())) {
                    completeFailedBatch(plan, batch, fields, null);
                    batch.put("reportError", "父级处方报告超过有界等待时间");
                    plan.setErrorMessage("父级处方报告超过有界等待时间");
                    plan.setAnalyzeEndTime(new Date());
                    persistFieldBatch(plan, batch, fields);
                    return progressView(plan, batch, null, plan.getErrorMessage());
                }
                Instant allChildrenDoneAt = Instant.now();
                batch.put("allChildrenDoneTs", allChildrenDoneAt.toString());
                metric(batch, "childPhaseWallMs", durationMs(batch.get("preflightDoneTs"), allChildrenDoneAt));
                finalizeParentReport(plan, batch, fields);
            }
        }
        persistFieldBatch(plan, batch, fields);
        return progressView(plan, batch, null, null);
    }

    private String inputFingerprint(Map<String, Object> payload) {
        try {
            byte[] canonical = objectMapper.copy()
                    .configure(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS, true)
                    .writeValueAsBytes(payload);
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(canonical));
        } catch (Exception e) {
            throw new BusinessException(500, "田块输入 fingerprint 生成失败");
        }
    }

    private void verifyFrozenInput(Map<String, Object> field) {
        Map<String, Object> payload = asMap(field.get("inputPayload"));
        String persisted = asString(field.get("inputFingerprint"));
        if (payload == null || !StringUtils.hasText(persisted)
                || !MessageDigest.isEqual(persisted.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                inputFingerprint(payload).getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
            throw new BusinessException(502, "田块恢复输入 fingerprint 不匹配");
        }
    }

    private int currentAttempt(Map<String, Object> field) {
        Integer attempt = asInteger(field.get("attempt"));
        return attempt == null ? 0 : attempt;
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> attemptLedger(Map<String, Object> field) {
        Object value = field.get("attempts");
        if (value instanceof List<?> list) return (List<Map<String, Object>>) list;
        List<Map<String, Object>> created = new ArrayList<>();
        field.put("attempts", created);
        return created;
    }

    private void recordAcceptedAttempt(Map<String, Object> field, int attempt, String taskId,
                                       String acceptedAt, Map<String, Object> identity) {
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("attempt", attempt);
        entry.put("taskId", taskId);
        entry.put("acceptedAt", acceptedAt);
        entry.put("inputFingerprint", field.get("inputFingerprint"));
        entry.put("canonicalExecution", new LinkedHashMap<>(identity));
        entry.put("status", "ACCEPTED");
        attemptLedger(field).add(entry);
    }

    private void finishCurrentAttempt(Map<String, Object> field, String status, String reportId, String error) {
        int attempt = currentAttempt(field);
        for (Map<String, Object> entry : attemptLedger(field)) {
            if (Objects.equals(asInteger(entry.get("attempt")), attempt)) {
                entry.put("status", status);
                entry.put("finishedAt", Instant.now().toString());
                if (StringUtils.hasText(reportId)) entry.put("reportId", reportId);
                if (StringUtils.hasText(error)) entry.put("error", error);
                return;
            }
        }
    }

    private void recoverLostChild(Map<String, Object> field, String reason) {
        verifyFrozenInput(field);
        int attempt = currentAttempt(field);
        int maxAttempts = Math.max(1, Math.min(cultivationAlgorithmConfig.getChildRecoveryMaxAttempts(), 3));
        if (attempt <= 0 || attempt >= maxAttempts) {
            throw new BusinessException(502, "田块任务恢复次数已耗尽: " + reason);
        }
        Instant detectedAt = Instant.now();
        field.putIfAbsent("recoveryDetectedAt", detectedAt.toString());
        field.putIfAbsent("recoveryDeadlineAt", detectedAt.plusMillis(
                Math.max(1000, cultivationAlgorithmConfig.getChildRecoveryDeadlineMs())).toString());
        metric(field, "recoveryDetectionMs", durationMs(field.get("submittedAt"), detectedAt));
        finishCurrentAttempt(field, "SUPERSEDED", null, reason);
        field.put("lastLostTaskId", field.get("taskId"));
        field.put("recoveryReason", reason);
        field.put("recoveryCount", attempt);
        field.put("status", "PENDING");
        field.remove("taskId");
        field.remove("canonicalExecution");
        field.remove("acceptedAt");
        field.remove("submittedAt");
        field.remove("progress");
        log.warn("operation=CULTIVATION_CHILD_RECOVERY outcome=RECONCILED fieldId={} attempt={} reason={}",
                field.get("fieldId"), attempt, reason);
    }

    private boolean recoveryDeadlineExceeded(Map<String, Object> field) {
        String deadline = asString(field.get("recoveryDeadlineAt"));
        if (!StringUtils.hasText(deadline)) return false;
        try {
            return Instant.now().isAfter(Instant.parse(deadline));
        } catch (Exception e) {
            return true;
        }
    }

    private void completeFailedBatch(TbPlantingPlan plan, Map<String, Object> batch,
                                     List<Map<String, Object>> fields, Map<String, Object> failedField) {
        fields.stream().filter(field -> "PENDING".equals(field.get("status")))
                .forEach(field -> field.put("status", "NOT_SUBMITTED"));
        String reason = asString(batch.get("failureReason"));
        if (!StringUtils.hasText(reason)) {
            reason = "田块 " + (failedField == null ? "unknown" : failedField.get("fieldId")) + ": "
                    + (failedField == null ? "执行失败" : failedField.get("error"));
        }
        batch.put("reportStatus", "FAILED");
        batch.put("reportError", reason);
        plan.setStatus(PlantingPlanStatusEnum.FAILED.getCode());
        plan.setErrorMessage(reason);
        plan.setAnalyzeEndTime(new Date());
    }

    private void persistFieldBatch(TbPlantingPlan plan, Map<String, Object> batch, List<Map<String, Object>> fields) {
        if (PlantingPlanStatusEnum.FAILED.getCode().equals(plan.getStatus()))
            fields.stream().filter(f -> "PENDING".equals(f.get("status"))).forEach(f -> f.put("status", "NOT_SUBMITTED"));
        List<Map<String, Object>> pendingPersistEvidence = fields.stream()
                .filter(field -> field.get("tChildComplete") != null && field.get("tPersistDone") == null)
                .toList();
        long persistenceStarted = System.nanoTime();
        plan.setResultJson(json(batch));
        List<Map<String, Object>> summaries = new ArrayList<>();
        for (Map<String, Object> field : fields) {
            Map<String, Object> summary = new LinkedHashMap<>(field);
            summary.remove("inputPayload");
            summary.remove("soilEligibility");
            summary.remove("resultJson");
            summary.remove("pdfObjectKey");
            summaries.add(summary);
        }
        Map<String, Object> parentSummary = new LinkedHashMap<>();
        parentSummary.put("schema", FIELD_BATCH_SCHEMA);
        parentSummary.put("reportStatus", batch.get("reportStatus"));
        parentSummary.put("parentReport", batch.get("parentReport"));
        parentSummary.put("fields", summaries);
        plan.setResultSummary(json(parentSummary));
        plan.setUpdateTime(new Date());
        plantingPlanService.updateById(plan);
        long persistenceMs = elapsedMs(persistenceStarted);
        Instant persistedAt = Instant.now();
        for (Map<String, Object> field : pendingPersistEvidence) {
            field.put("tPersistDone", persistedAt.toString());
            field.put("tChildComplete", persistedAt.toString());
            metric(field, "persistMs", persistenceMs);
            metric(field, "childTotalMs", durationMs(field.get("tChildStart"), persistedAt));
            log.info("CULTIVATION_PERF stage=field_persist parentTaskId={} fieldId={} childTaskId={} persistMs={} tPersistDone={}",
                    plan.getId(), field.get("fieldId"), field.get("taskId"), persistenceMs, persistedAt);
        }
        if (!pendingPersistEvidence.isEmpty()) {
            // Persist the measured timestamp/latency as auditable task evidence.
            plan.setResultJson(json(batch));
            List<Map<String, Object>> persistedSummaries = new ArrayList<>();
            for (Map<String, Object> field : fields) {
                Map<String, Object> summary = new LinkedHashMap<>(field);
                summary.remove("inputPayload");
                summary.remove("soilEligibility");
                summary.remove("resultJson");
                summary.remove("pdfObjectKey");
                persistedSummaries.add(summary);
            }
            parentSummary.put("fields", persistedSummaries);
            plan.setResultSummary(json(parentSummary));
            plan.setUpdateTime(new Date());
            plantingPlanService.updateById(plan);
        }
    }

    private Map<String, Object> readFieldBatch(TbPlantingPlan plan) {
        if (!StringUtils.hasText(plan.getResultJson())) return null;
        try {
            Map<String, Object> root = objectMapper.readValue(plan.getResultJson(), new TypeReference<>() {});
            return FIELD_BATCH_SCHEMA.equals(root.get("schema")) || LEGACY_FIELD_BATCH_SCHEMA.equals(root.get("schema"))
                    ? root : null;
        } catch (Exception e) { throw new BusinessException(500, "逐田块执行快照解析失败"); }
    }

    private void finalizeParentReport(TbPlantingPlan plan, Map<String, Object> batch,
                                      List<Map<String, Object>> fields) {
        long aggregationStarted = System.nanoTime();
        Map<String, Object> parent = new LinkedHashMap<>();
        parent.put("id", plan.getId().toString());
        parent.put("planName", plan.getPlanName());
        parent.put("farmId", plan.getFarmId() == null ? null : plan.getFarmId().toString());
        parent.put("season", readInputValue(plan, "seasonId", "season", "year"));
        parent.put("selectedFieldCount", fields.size());
        parent.put("generatedAt", Instant.now().toString());
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("schema", FIELD_BATCH_SCHEMA);
        payload.put("parent", parent);
        payload.put("fields", fields);
        metric(batch, "parentAggregationMs", elapsedMs(aggregationStarted));
        batch.put("aggregationDoneTs", Instant.now().toString());
        batch.put("reportStatus", "GENERATING");
        try {
            long reportStarted = System.nanoTime();
            byte[] pdf = postBytes("/report/parent/pdf", payload);
            metric(batch, "finalReportMs", elapsedMs(reportStarted));
            batch.put("reportDoneTs", Instant.now().toString());
            requireValidPdf(pdf, "父级处方 PDF");
            String key = buildPdfObjectKey(plan.getId());
            long uploadStarted = System.nanoTime();
            uploadBytesWithRetryClassification(key, pdf);
            metric(batch, "finalReportUploadMs", elapsedMs(uploadStarted));
            Map<String, Object> report = new LinkedHashMap<>();
            report.put("reportId", "parent-" + plan.getId());
            report.put("objectKey", key);
            report.put("fieldCount", fields.size());
            report.put("generatedAt", Instant.now().toString());
            batch.put("parentReport", report);
            batch.put("reportStatus", "SUCCESS");
            batch.put("schema", FIELD_BATCH_SCHEMA);
            plan.setAlgorithmReportId("parent-" + plan.getId());
            plan.setPdfObjectKey(key);
            plan.setStatus(PlantingPlanStatusEnum.SUCCESS.getCode());
            plan.setErrorMessage(null);
            plan.setAnalyzeEndTime(new Date());
            Instant completedAt = Instant.now();
            batch.put("completeTs", completedAt.toString());
            metric(batch, "totalWallMs", durationMs(batch.get("startTs"), completedAt));
        } catch (TransientDependencyException e) {
            addMetric(batch, "transientReportFailureCount", 1L);
            batch.put("reportStatus", "RETRY_WAIT");
            batch.put("reportError", safeMessage(e));
            batch.put("lastTransientReportErrorAt", Instant.now().toString());
            plan.setStatus(PlantingPlanStatusEnum.RUNNING.getCode());
            plan.setAnalyzeEndTime(null);
            plan.setErrorMessage(null);
            log.warn("父级处方报告暂不可用，将在总期限内重试 planId={} reason={}",
                    plan.getId(), safeMessage(e));
        } catch (Exception e) {
            batch.put("reportStatus", "FAILED");
            batch.put("reportError", e.getMessage());
            plan.setStatus(PlantingPlanStatusEnum.FAILED.getCode());
            plan.setErrorMessage("父级汇总报告生成失败: " + e.getMessage());
            plan.setAnalyzeEndTime(new Date());
        }
    }

    private Object readInputValue(TbPlantingPlan plan, String... keys) {
        if (!StringUtils.hasText(plan.getInputParams())) return null;
        try {
            Map<String, Object> values = objectMapper.readValue(plan.getInputParams(), new TypeReference<>() {});
            for (String key : keys) if (values.get(key) != null) return values.get(key);
        } catch (Exception ignored) {
            // Input was already validated when the plan was created; report metadata may remain absent.
        }
        return null;
    }

    private String json(Object value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (Exception e) { throw new BusinessException(500, "逐田块执行快照保存失败"); }
    }

    private void uploadPdfToMinio(TbPlantingPlan plan, String reportId) {
        if (!StringUtils.hasText(reportId) || plan.getId() == null) {
            throw new BusinessException(502, "栽培报告 identity 缺失");
        }
        String objectKey = buildPdfObjectKey(plan.getId());
        byte[] pdfBytes = getBytes("/download/pdf/" + reportId);
        requireValidPdf(pdfBytes, "PDF 报告");
        uploadBytesWithRetryClassification(objectKey, pdfBytes);
        plan.setPdfObjectKey(objectKey);
        log.info("operation=PLANTING_PLAN_PDF_UPLOAD outcome=SUCCEEDED planId={}", plan.getId());
    }

    private static String buildPdfObjectKey(Long planId) {
        return PDF_OBJECT_KEY_TEMPLATE.formatted(planId);
    }

    private void uploadBytesWithRetryClassification(String objectKey, byte[] pdfBytes) {
        try {
            rustFsObjectService.uploadBytes(objectKey, pdfBytes, MediaType.APPLICATION_PDF_VALUE);
            if (!Boolean.TRUE.equals(rustFsObjectService.exists(objectKey).join())) {
                throw new IllegalStateException("uploaded object was not visible to a head request");
            }
        } catch (Exception e) {
            throw new TransientDependencyException("对象存储暂不可用", e);
        }
    }

    private void requirePdfObjectAvailable(Long planId, String objectKey) {
        try {
            if (!Boolean.TRUE.equals(rustFsObjectService.exists(objectKey).join())) {
                log.warn("operation=PLANTING_PLAN_PDF_OBJECT_GATE outcome=MISSING planId={}", planId);
                throw new BusinessException(410, "历史 PDF 产物缺失，请重新生成");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.error("operation=PLANTING_PLAN_PDF_OBJECT_GATE outcome=FAILED planId={} errorClass={}",
                    planId, e.getClass().getSimpleName());
            throw new BusinessException(503, "PDF 对象存储暂不可用");
        }
    }

    private void requireCurrentStorageNamespace(TbPlantingPlan plan) {
        if (StringUtils.hasText(plan.getExecutionStorageNamespace())
                && !Objects.equals(plan.getExecutionStorageNamespace(), storageNamespace)) {
            log.warn("operation=PLANTING_PLAN_STORAGE_NAMESPACE_GATE outcome=MISMATCH planId={}", plan.getId());
            throw new BusinessException(409, "任务产物属于另一个本地运行实例，请在原运行实例下载或重新生成");
        }
    }

    private void requireValidPdf(byte[] pdfBytes, String label) {
        if (pdfBytes == null || pdfBytes.length < 5
                || pdfBytes[0] != '%' || pdfBytes[1] != 'P' || pdfBytes[2] != 'D'
                || pdfBytes[3] != 'F' || pdfBytes[4] != '-') {
            throw new BusinessException(502, label + "无效");
        }
    }

    private void handleFailed(TbPlantingPlan plan, Map<String, Object> data) {
        plan.setStatus(PlantingPlanStatusEnum.FAILED.getCode());
        plan.setAnalyzeEndTime(new Date());
        plan.setUpdateTime(new Date());
        String error = asString(data.get("error"));
        if (!StringUtils.hasText(error)) {
            error = asString(data.get("message"));
        }
        plan.setErrorMessage(error);
        plantingPlanService.updateById(plan);
    }

    private Map<String, Object> buildResultSummary(Map<String, Object> resultJson) {
        Map<String, Object> planRoot = resolvePlanRoot(resultJson);
        Map<String, Object> original = orEmpty(asMap(planRoot.get("original_input")));
        Map<String, Object> summaryBlock = orEmpty(asMap(planRoot.get("summary")));
        Map<String, Object> tables = orEmpty(asMap(planRoot.get("tables")));
        Map<String, Object> recommendations = orEmpty(asMap(planRoot.get("recommendations")));
        Map<String, Object> computed = orEmpty(asMap(planRoot.get("computed")));
        Map<String, Object> frontend = orEmpty(asMap(computed.get("frontend_report_v2")));
        Map<String, Object> basic = orEmpty(asMap(frontend.get("basic")));
        Map<String, Object> dates = orEmpty(asMap(frontend.get("dates")));
        Map<String, Object> metadata = orEmpty(asMap(frontend.get("meta")));
        Map<String, Object> yield = orEmpty(asMap(frontend.get("yield")));
        Map<String, Object> water = orEmpty(asMap(frontend.get("water")));
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("reportId", resultJson.get("report_id"));
        putIfPresent(summary, "plantingVariety", firstPresent(planRoot.get("plantingVariety"),
                original.get("plantingVariety"), original.get("varietyName"), original.get("variety"),
                basic.get("variety"), summaryBlock.get("栽培品种"), planRoot.get("品种名称")));
        putIfPresent(summary, "targetYield", firstPresent(planRoot.get("targetYield"),
                original.get("targetYield"), summaryBlock.get("目标产量_kg每亩"),
                basic.get("target_yield_kg_mu"), yield.get("target_kg_mu")));
        putIfPresent(summary, "actualSowingDate", firstPresent(planRoot.get("actualSowingDate"),
                original.get("actualSowingDate"), original.get("sowingDate"), summaryBlock.get("播种期"),
                dates.get("sowing"), metadata.get("sowing_date")));
        putIfPresent(summary, "actualTransplantDate", firstPresent(planRoot.get("actualTransplantDate"),
                original.get("actualTransplantDate"), original.get("transplantDate"), summaryBlock.get("移栽期"),
                dates.get("transplant"), metadata.get("transplant_date")));
        putIfPresent(summary, "growthStages", firstPresent(tables.get("生育进程"), frontend.get("stages")));
        Object fertilizer = firstPresent(recommendations.get("fertilizer_plan"), tables.get("肥料施用"));
        putIfPresent(summary, "fertilizerPlan", fertilizer);
        putIfPresent(summary, "waterManagement", firstPresent(planRoot.get("water_management"),
                tables.get("水分管理"), water));
        return summary;
    }

    private Map<String, Object> orEmpty(Map<String, Object> value) {
        return value == null ? Collections.emptyMap() : value;
    }

    private Object firstPresent(Object... values) {
        for (Object value : values) {
            if (value == null) continue;
            if (value instanceof String text && !StringUtils.hasText(text)) continue;
            if (value instanceof Map<?, ?> map && map.isEmpty()) continue;
            return value;
        }
        return null;
    }

    private void putIfPresent(Map<String, Object> target, String key, Object value) {
        if (value != null) target.put(key, value);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> resolvePlanRoot(Map<String, Object> resultJson) {
        Object plan = resultJson.get("plan");
        if (plan instanceof Map<?, ?> planMap) {
            Map<String, Object> root = new HashMap<>();
            planMap.forEach((k, v) -> root.put(String.valueOf(k), v));
            return root;
        }
        return resultJson;
    }

    @SuppressWarnings("unchecked")
    private PlantingPlanVO progressView(TbPlantingPlan plan, Map<String, Object> batch,
                                        Integer explicitProgress, String explicitMessage) {
        PlantingPlanVO vo = new PlantingPlanVO();
        vo.setId(plan.getId());
        vo.setPlanName(plan.getPlanName());
        vo.setStatus(plan.getStatus());
        vo.setErrorMessage(plan.getErrorMessage());
        vo.setAnalyzeStartTime(plan.getAnalyzeStartTime());
        vo.setAnalyzeEndTime(plan.getAnalyzeEndTime());
        vo.setUpdateTime(plan.getUpdateTime());
        if (batch == null) {
            vo.setProgress(explicitProgress == null
                    ? (PlantingPlanStatusEnum.SUCCESS.getCode().equals(plan.getStatus()) ? 100 : 0)
                    : explicitProgress);
            vo.setProgressMessage(explicitMessage);
            return vo;
        }
        List<Map<String, Object>> fields = (List<Map<String, Object>>) batch.getOrDefault("fields", List.of());
        int total = fields.size();
        int completed = (int) fields.stream().filter(f -> "SUCCESS".equals(f.get("status"))).count();
        int running = (int) fields.stream().filter(f -> "RUNNING".equals(f.get("status"))).count();
        int failed = (int) fields.stream().filter(f -> "FAILED".equals(f.get("status"))).count();
        List<String> active = fields.stream().filter(f -> "RUNNING".equals(f.get("status")))
                .map(f -> asString(f.get("fieldId"))).filter(Objects::nonNull).toList();
        List<Map<String, Object>> statuses = new ArrayList<>();
        for (Map<String, Object> field : fields) {
            Map<String, Object> status = new LinkedHashMap<>();
            status.put("fieldId", field.get("fieldId"));
            status.put("status", field.get("status"));
            status.put("progress", field.get("progress"));
            statuses.add(status);
        }
        vo.setTotalFields(total);
        vo.setCompletedFields(completed);
        vo.setRunningFields(running);
        vo.setFailedFields(failed);
        vo.setActiveFieldIds(active);
        vo.setPerFieldStatus(statuses);
        vo.setProgress(explicitProgress == null ? (total == 0 ? 0 : 100 * completed / total) : explicitProgress);
        vo.setProgressMessage(explicitMessage == null ? "逐田块完成 " + completed + "/" + total : explicitMessage);
        return vo;
    }

    private boolean deadlineExceeded(Date startedAt) {
        return startedAt == null || Duration.between(startedAt.toInstant(), Instant.now()).toMillis()
                > cultivationAlgorithmConfig.getPollMaxWaitMs();
    }

    private boolean deadlineExceeded(String startedAt) {
        try {
            return !StringUtils.hasText(startedAt)
                    || Duration.between(Instant.parse(startedAt), Instant.now()).toMillis()
                    > cultivationAlgorithmConfig.getPollMaxWaitMs();
        } catch (Exception e) {
            return true;
        }
    }

    @SuppressWarnings("unchecked")
    private void metric(Map<String, Object> owner, String key, long value) {
        Map<String, Object> metrics = owner.get("metrics") instanceof Map<?, ?> existing
                ? (Map<String, Object>) existing : new LinkedHashMap<>();
        owner.put("metrics", metrics);
        metrics.put(key, value);
    }

    @SuppressWarnings("unchecked")
    private void addMetric(Map<String, Object> owner, String key, long delta) {
        Map<String, Object> metrics = owner.get("metrics") instanceof Map<?, ?> existing
                ? (Map<String, Object>) existing : new LinkedHashMap<>();
        owner.put("metrics", metrics);
        Object current = metrics.get(key);
        long value = current instanceof Number number ? number.longValue() : 0L;
        metrics.put(key, value + delta);
    }

    private long elapsedMs(long startedNanos) {
        return Duration.ofNanos(System.nanoTime() - startedNanos).toMillis();
    }

    private long durationMs(Object startedAt, Instant endedAt) {
        try {
            return Duration.between(Instant.parse(asString(startedAt)), endedAt).toMillis();
        } catch (Exception e) {
            return 0L;
        }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> asMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            return null;
        }
        Map<String, Object> result = new HashMap<>();
        map.forEach((k, v) -> result.put(String.valueOf(k), v));
        return result;
    }

    private Map<String, Object> buildAlgorithmPayload(TbPlantingPlan plan) {
        Map<String, Object> payload = new HashMap<>();
        if (StringUtils.hasText(plan.getInputParams())) {
            try {
                payload.putAll(objectMapper.readValue(plan.getInputParams(), new TypeReference<>() {
                }));
            } catch (Exception e) {
                throw new BusinessException(400, "方案参数解析失败");
            }
        }
        if (plan.getRepLongitude() != null) {
            payload.put("longitude", plan.getRepLongitude().doubleValue());
        }
        if (plan.getRepLatitude() != null) {
            payload.put("latitude", plan.getRepLatitude().doubleValue());
        }
        if (StringUtils.hasText(plan.getRepLocation())) {
            payload.put("location", plan.getRepLocation());
        }
        Object optionsObj = payload.get("options");
        Map<String, Object> options;
        if (optionsObj instanceof Map<?, ?> optionsMap) {
            options = new HashMap<>();
            optionsMap.forEach((k, v) -> options.put(String.valueOf(k), v));
        } else {
            options = new HashMap<>();
        }
        if (!options.containsKey("allow_non_weather_defaults")
                && cultivationAlgorithmConfig.getDefaultOptions().isAllowNonWeatherDefaults()) {
            options.put("allow_non_weather_defaults", true);
        }
        payload.put("options", options);
        return payload;
    }

    private void attachSoilPayload(Map<String, Object> payload, CultivationSoilEligibilityVO eligibility) {
        Map<String, Object> soil = new LinkedHashMap<>();
        putSoilValue(soil, eligibility, "organic_matter_g_per_kg");
        putSoilValue(soil, eligibility, "total_n_g_per_kg");
        // Optional Canonical validation field: explicitly preserve unknown data.
        SoilVariableEligibilityVO moisture = eligibility.getVariables().get("moisture_g_per_kg");
        soil.put("moisture_g_per_kg", moisture == null ? null : moisture.getValue());
        soil.put("source", "smart-rice-soil-eligibility");
        payload.put("externalSoil", soil);
    }

    private void putSoilValue(Map<String, Object> soil, CultivationSoilEligibilityVO eligibility, String key) {
        SoilVariableEligibilityVO value = eligibility.getVariables().get(key);
        if (value == null || value.getValue() == null) throw new BusinessException(422, "土壤指标缺失: " + key);
        soil.put(key, value.getValue());
    }

    /**
     * 调用栽培业务接口前先探活（WebClient 基址已含 /cultivation）。
     * 正式路径：GET /cultivation/health。
     */
    private void ensureCultivationHealthy() {
        try {
            Map<String, Object> resp = cultivationAlgorithmWebClient.get()
                    .uri("/health")
                    .headers(this::applyApiKey)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block();
            Map<String, Object> data = extractData(resp);
            Object ok = data.get("ok");
            boolean healthy = Boolean.TRUE.equals(ok)
                    || "true".equalsIgnoreCase(String.valueOf(ok));
            if (!healthy) {
                log.warn("operation=CULTIVATION_HEALTH outcome=NOT_READY");
                throw new BusinessException(503, "栽培算法服务未就绪，请稍后重试");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_HEALTH outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            throw new BusinessException(503, "栽培算法服务不可用，请稍后重试");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_HEALTH outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new BusinessException(503, "栽培算法服务不可用，请稍后重试");
        }
    }

    private Map<String, Object> postJson(String path, Map<String, Object> body) {
        ensureCultivationHealthy();
        return postJsonWithoutHealth(path, body);
    }

    private Map<String, Object> postJsonWithoutHealth(String path, Map<String, Object> body) {
        try {
            return cultivationAlgorithmWebClient.post()
                    .uri(path)
                    .headers(this::applyApiKey)
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block();
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_EXECUTE outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            if (isTransientStatus(e.getStatusCode().value())) {
                throw new TransientDependencyException("栽培算法服务暂不可用", e);
            }
            throw new BusinessException(502, "栽培算法服务调用失败");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_EXECUTE outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new TransientDependencyException("栽培算法服务暂不可用", e);
        }
    }

    private Map<String, Object> getJson(String path) {
        try {
            return cultivationAlgorithmWebClient.get()
                    .uri(path)
                    .headers(this::applyApiKey)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block();
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_QUERY outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            if (e.getStatusCode().value() == 404) {
                throw new MissingCanonicalTaskException("Canonical 已受理田块任务不存在", e);
            }
            if (isTransientStatus(e.getStatusCode().value())) {
                throw new TransientDependencyException("栽培算法进度查询暂不可用", e);
            }
            throw new BusinessException(502, "栽培算法进度查询失败");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_QUERY outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new TransientDependencyException("栽培算法服务暂不可用", e);
        }
    }

    private Map<String, Object> getJsonMap(String path) {
        try {
            return cultivationAlgorithmWebClient.get()
                    .uri(path)
                    .headers(this::applyApiKey)
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block();
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_JSON_DOWNLOAD outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            if (isTransientStatus(e.getStatusCode().value())) {
                throw new TransientDependencyException("栽培 JSON 结果暂不可用", e);
            }
            throw new BusinessException(502, "下载 JSON 结果失败");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_JSON_DOWNLOAD outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new TransientDependencyException("栽培 JSON 结果暂不可用", e);
        }
    }

    private byte[] getBytes(String path) {
        try {
            return cultivationAlgorithmWebClient.get()
                    .uri(path)
                    .headers(this::applyApiKey)
                    .accept(MediaType.APPLICATION_PDF, MediaType.APPLICATION_OCTET_STREAM)
                    .retrieve()
                    .bodyToMono(byte[].class)
                    .block();
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_PDF_DOWNLOAD outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            if (isTransientStatus(e.getStatusCode().value())) {
                throw new TransientDependencyException("栽培 PDF 结果暂不可用", e);
            }
            throw new BusinessException(502, "下载 PDF 报告失败");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_PDF_DOWNLOAD outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new TransientDependencyException("栽培 PDF 结果暂不可用", e);
        }
    }

    private byte[] postBytes(String path, Map<String, Object> body) {
        try {
            return cultivationAlgorithmWebClient.post()
                    .uri(path)
                    .headers(this::applyApiKey)
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_PDF)
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(byte[].class)
                    .block();
        } catch (WebClientResponseException e) {
            log.error("operation=CULTIVATION_REPORT outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            if (isTransientStatus(e.getStatusCode().value())) {
                throw new TransientDependencyException("父级处方报告服务暂不可用", e);
            }
            throw new BusinessException(502, "生成父级处方报告失败");
        } catch (Exception e) {
            log.error("operation=CULTIVATION_PARENT_REPORT outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            throw new TransientDependencyException("父级处方报告服务暂不可用", e);
        }
    }

    private boolean isTransientStatus(int status) {
        return status == 408 || status == 425 || status == 429 || status >= 500;
    }

    private static final class TransientDependencyException extends RuntimeException {
        private TransientDependencyException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private static final class MissingCanonicalTaskException extends RuntimeException {
        private MissingCanonicalTaskException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private void applyApiKey(HttpHeaders headers) {
        if (StringUtils.hasText(cultivationAlgorithmConfig.getApiKey())) {
            headers.set("X-API-Key", cultivationAlgorithmConfig.getApiKey());
        }
    }

    private TbPlantingPlan requirePlan(Long planId) {
        TbPlantingPlan plan = plantingPlanService.getById(planId);
        if (plan == null) {
            throw new BusinessException(404, "种植方案不存在");
        }
        farmScopeService.requirePlantingPlanAccess(planId);
        return plan;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> extractData(Map<String, Object> resp) {
        Object data = resp == null ? null : resp.get("data");
        if (data instanceof Map<?, ?> map) {
            Map<String, Object> result = new HashMap<>();
            map.forEach((k, v) -> result.put(String.valueOf(k), v));
            return result;
        }
        return Collections.emptyMap();
    }

    private String extractTaskId(Map<String, Object> resp) {
        return asString(extractData(resp).get("task_id"));
    }

    private String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private Integer asInteger(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            return number.intValue();
        }
        try {
            return new BigDecimal(String.valueOf(value)).intValue();
        } catch (Exception e) {
            return null;
        }
    }
}
