package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.vo.CogTransferTaskVO;
import com.smartrice.gis.service.CogTransferTaskService;
import com.smartrice.gis.service.prescription.CogTransferJson;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

/**
 * 输入影像 COG：complete 后登记 → Python /rgb/cog/convert → 轮询回写 busi.cog_transfer（T1，停写 tb_cog）。
 */
@Slf4j
@Service
public class CogTransferTaskServiceImpl implements CogTransferTaskService {

    private static final int SYNC_SCAN_LIMIT = 20;
    private static final DateTimeFormatter TS_FMT =
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneId.systemDefault());

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource
    private ObjectMapper objectMapper;

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    @Resource
    private CogRegistrationService cogRegistrationService;

    @Resource
    private CogRegistrationLedger cogRegistrationLedger;

    @Override
    public void enqueue(Long prescriptionTaskId) {
        CogRegistrationService.Outcome outcome = cogRegistrationService.ensure(prescriptionTaskId);
        log.info("operation=ENSURE_COG caller=CHUNK_COMPLETE outcome={} taskId={} fileRole=image cogPurpose=INPUT_COG",
                outcome, prescriptionTaskId);
    }

    @Override
    @Scheduled(fixedDelayString = "${rice-algorithms.prescription.cog-sync-interval-ms:5000}")
    public void scanAndSync() {
        List<BusiPrescriptionTask> tasks = busiPrescriptionTaskMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTask>()
                        .apply("cog_transfer IS NOT NULL AND cog_transfer::text <> '{}'::text")
                        .apply("cog_transfer->>'status' IN ('pending','running')")
                        .apply("cog_transfer->>'cogTaskId' IS NOT NULL")
                        .orderByAsc(BusiPrescriptionTask::getUpdateTime)
                        .last("LIMIT " + SYNC_SCAN_LIMIT));
        for (BusiPrescriptionTask task : tasks) {
            syncOne(task);
        }
        scanIndeterminateClaims();
        backfillMissingTasks();
    }

    private void scanIndeterminateClaims() {
        List<BusiPrescriptionTask> claims = busiPrescriptionTaskMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTask>()
                        .apply("cog_transfer->>'status' IN ('registering','registration_indeterminate')")
                        .orderByAsc(BusiPrescriptionTask::getUpdateTime)
                        .last("LIMIT " + SYNC_SCAN_LIMIT));
        for (BusiPrescriptionTask task : claims) {
            if (!cogRegistrationLedger.expireIndeterminate(task.getId())) {
                log.debug("operation=ENSURE_COG outcome=CLAIM_PENDING_RECONCILIATION taskId={}", task.getId());
            }
        }
    }

    private void backfillMissingTasks() {
        try {
            Path root = Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                    .toAbsolutePath().normalize();
            if (!Files.isDirectory(root)) {
                return;
            }
            try (java.util.stream.Stream<Path> dirs = Files.list(root)) {
                dirs.filter(Files::isDirectory).forEach(taskDir -> {
                    String name = taskDir.getFileName().toString();
                    Long taskId;
                    try {
                        taskId = Long.parseLong(name);
                    } catch (NumberFormatException e) {
                        return;
                    }
                    Path image = taskDir.resolve("image.tif");
                    if (!Files.isRegularFile(image)) {
                        return;
                    }
                    BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(taskId);
                    if (busi == null) {
                        return;
                    }
                    Map<String, Object> cog = CogTransferJson.parse(objectMapper, busi.getCogTransfer());
                    if (!CogTransferJson.isEmpty(cog)) {
                        return;
                    }
                    try {
                        CogRegistrationService.Outcome outcome = cogRegistrationService.ensure(taskId);
                        log.info("operation=ENSURE_COG caller=SCHEDULER outcome={} taskId={} fileRole=image cogPurpose=INPUT_COG",
                                outcome, taskId);
                    } catch (Exception e) {
                        log.warn("operation=COG_FALLBACK_REGISTER outcome=FAILED taskId={} errorClass={}",
                                taskId, e.getClass().getSimpleName());
                    }
                });
            }
        } catch (Exception e) {
            log.warn("operation=COG_FALLBACK_SCAN outcome=FAILED errorClass={}", e.getClass().getSimpleName());
        }
    }

    private void syncOne(BusiPrescriptionTask busi) {
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, busi.getCogTransfer());
        String pyTaskId = asString(cog.get("cogTaskId"));
        if (!StringUtils.hasText(pyTaskId)) {
            failCog(busi, cog, "COG_TASK_IDENTITY_MISSING", "COG 任务 identity 缺失");
            return;
        }
        if (cogDeadlineExceeded(cog)) {
            failCog(busi, cog, "COG_TASK_TIMEOUT", "COG 转换超过有界等待时间");
            return;
        }
        try {
            Map<String, Object> resp = prescriptionRgbWebClient.get()
                    .uri("/cog/status/" + encodePath(pyTaskId))
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block(Duration.ofMillis(Math.max(1_000L, prescriptionAlgorithmConfig.getCogStatusTimeoutMs())));
            Map<String, Object> data = resp == null ? null : asMap(resp.get("data"));
            if (data == null) {
                failCog(busi, cog, "COG_BAD_RESPONSE", "COG 状态响应缺少 data");
                return;
            }
            String status = asString(data.get("status"));
            cog.put("progress", asInt(data.get("progress"), asInt(cog.get("progress"), 0)));
            cog.put("message", asString(data.get("message")));
            CogTransferJson.touchUpdate(cog);
            if ("success".equals(status)) {
                Map<String, Object> result = asMap(data.get("result"));
                if (result == null || !StringUtils.hasText(asString(result.get("cog_path")))) {
                    failCog(busi, cog, "COG_RESULT_MISSING", "COG 成功响应缺少结果路径");
                    return;
                }
                boolean reused = false;
                if (result != null) {
                    String cogPath = asString(result.get("cog_path"));
                    Path resultPath = Paths.get(cogPath).toAbsolutePath().normalize();
                    if (!Files.isRegularFile(resultPath) || Files.size(resultPath) <= 0) {
                        failCog(busi, cog, "COG_ARTIFACT_MISSING", "COG 成功响应对应文件不存在或为空");
                        return;
                    }
                    cog.put("cogPath", cogPath);
                    Object bbox = result.get("bbox");
                    if (bbox instanceof List<?> list && list.size() >= 4) {
                        cog.put("bbox", String.join(",", list.stream().map(String::valueOf).toList()));
                    }
                    cog.put("width", asInt(result.get("width"), null));
                    cog.put("height", asInt(result.get("height"), null));
                    cog.put("crs", asString(result.get("crs")));
                    reused = Boolean.TRUE.equals(result.get("reused"))
                            || Boolean.TRUE.equals(result.get("skipped_convert"));
                    if (StringUtils.hasText(cogPath)) {
                        try {
                            cog.put("cogSize", Files.size(Paths.get(cogPath)));
                        } catch (Exception e) {
                            log.debug("operation=COG_FILE_SIZE_READ outcome=FAILED taskId={} errorClass={}",
                                    busi.getId(), e.getClass().getSimpleName());
                        }
                    }
                }
                cog.put("status", STATUS_SUCCESS);
                cog.put("progress", 100);
                cog.put("message", reused ? "已是合格 COG，复用源路径" : "转换完成");
                cog.put("finishTime", System.currentTimeMillis());
                log.info("COG 转换成功(busi) taskId={} cogTaskId={}", busi.getId(), pyTaskId);
            } else if ("failed".equals(status)) {
                cog.put("status", STATUS_FAILED);
                String workerErrorClass = asString(data.get("error_class"));
                cog.put("errorClass", StringUtils.hasText(workerErrorClass)
                        ? workerErrorClass : "COG_CONVERSION_FAILED");
                cog.put("errorMessage", "COG 转换失败");
                cog.put("finishTime", System.currentTimeMillis());
                log.warn("operation=COG_TRANSFER outcome=FAILED taskId={} errorClass={}",
                        busi.getId(), cog.get("errorClass"));
            } else if ("running".equals(status) || "pending".equals(status)) {
                cog.put("status", STATUS_RUNNING);
            } else {
                failCog(busi, cog, "COG_INVALID_STATUS", "COG 服务返回无效任务状态");
                return;
            }
            persistCogIfCurrent(busi, cog, pyTaskId);
        } catch (WebClientResponseException.NotFound e) {
            recoverMissingAdapterTask(busi, cog, pyTaskId);
        } catch (WebClientResponseException e) {
            if (!isTransientStatus(e.getStatusCode().value())) {
                failCog(busi, cog, "COG_STATUS_HTTP_ERROR",
                        "COG 状态查询被服务拒绝（HTTP " + e.getStatusCode().value() + "）");
                return;
            }
            recordDeferredSyncError(busi, cog, e);
        } catch (Exception e) {
            recordDeferredSyncError(busi, cog, e);
        }
    }

    private void recoverMissingAdapterTask(BusiPrescriptionTask busi, Map<String, Object> cog, String lostTaskId) {
        int attempts = asInt(cog.get("recoveryAttempts"), 0);
        if (cogDeadlineExceeded(cog) || attempts >= Math.max(0, prescriptionAlgorithmConfig.getCogRecoveryMaxAttempts())) {
            failCog(busi, cog, "COG_ORPHAN_TASK", "Adapter 中不存在 COG 任务，自动恢复次数已耗尽");
            return;
        }
        String source = asString(cog.get("sourcePath"));
        String output = cogOutputPath(busi.getId()).toString();
        if (!StringUtils.hasText(source) || !Files.isRegularFile(Paths.get(source))) {
            failCog(busi, cog, "COG_RECOVERY_SOURCE_MISSING", "COG 恢复所需源文件不存在");
            return;
        }
        try {
            String recoveredTaskId = callPythonConvert(source, output);
            CogTransferJson.recordSuperseded(cog, "CANONICAL_404_RECOVERY", System.currentTimeMillis());
            cog.put("cogTaskId", recoveredTaskId);
            cog.put("cogPath", output);
            cog.put("recoveredFromTaskId", lostTaskId);
            cog.put("recoveryAttempts", attempts + 1);
            cog.put("status", STATUS_PENDING);
            cog.put("message", "Adapter 重启后已自动恢复 COG 转换");
            cog.put("lastSyncError", null);
            CogTransferJson.touchUpdate(cog);
            persistCogIfCurrent(busi, cog, lostTaskId);
            log.warn("COG orphan 任务已自动恢复 taskId={} oldCogTaskId={} newCogTaskId={}",
                    busi.getId(), lostTaskId, recoveredTaskId);
        } catch (WebClientResponseException recoveryError) {
            if (!isTransientStatus(recoveryError.getStatusCode().value())) {
                failCog(busi, cog, "COG_RECOVERY_REJECTED",
                        "COG 恢复请求被服务拒绝（HTTP " + recoveryError.getStatusCode().value() + "）");
                return;
            }
            recordRecoveryDeferred(busi, cog, lostTaskId, recoveryError);
        } catch (Exception recoveryError) {
            recordRecoveryDeferred(busi, cog, lostTaskId, recoveryError);
        }
    }

    private void recordRecoveryDeferred(BusiPrescriptionTask busi, Map<String, Object> cog,
                                        String lostTaskId, Exception recoveryError) {
        cog.put("lastSyncError", "COG_RECOVERY_DEFERRED: " + recoveryError.getClass().getSimpleName());
        cog.put("lastSyncErrorTime", System.currentTimeMillis());
        CogTransferJson.touchUpdate(cog);
        persistCogIfCurrent(busi, cog, lostTaskId);
        log.warn("operation=COG_ORPHAN_RECOVERY outcome=DEFERRED taskId={} cogTaskId={} errorClass={}",
                busi.getId(), lostTaskId, recoveryError.getClass().getSimpleName());
    }

    private void recordDeferredSyncError(BusiPrescriptionTask busi, Map<String, Object> cog, Exception error) {
        cog.put("lastSyncError", error.getClass().getSimpleName());
        cog.put("lastSyncErrorTime", System.currentTimeMillis());
        CogTransferJson.touchUpdate(cog);
        persistCogIfCurrent(busi, cog, asString(cog.get("cogTaskId")));
        log.warn("operation=COG_STATUS_SYNC outcome=DEFERRED taskId={} cogTaskId={} errorClass={}",
                busi.getId(), cog.get("cogTaskId"), error.getClass().getSimpleName());
    }

    private boolean isTransientStatus(int status) {
        return status == 408 || status == 425 || status == 429 || status >= 500;
    }

    private boolean cogDeadlineExceeded(Map<String, Object> cog) {
        Long created = asLong(cog.get("createTime"));
        return created == null || System.currentTimeMillis() - created
                > Math.max(1, prescriptionAlgorithmConfig.getCogRunningTimeoutMs());
    }

    private void failCog(BusiPrescriptionTask busi, Map<String, Object> cog, String errorClass, String message) {
        cog.put("status", STATUS_FAILED);
        cog.put("errorClass", errorClass);
        cog.put("errorMessage", message);
        cog.put("message", "转换失败");
        cog.put("finishTime", System.currentTimeMillis());
        CogTransferJson.touchUpdate(cog);
        persistCogIfCurrent(busi, cog, asString(cog.get("cogTaskId")));
        log.warn("operation=COG_TRANSFER outcome=FAILED taskId={} errorClass={}", busi.getId(), errorClass);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public CogTransferTaskVO retry(Long prescriptionTaskId) {
        if (busiPrescriptionTaskMapper.lockForCogRegistration(prescriptionTaskId) == null) {
            throw new BusinessException(404, "任务不存在");
        }
        BusiPrescriptionTask busi = requireBusi(prescriptionTaskId);
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, busi.getCogTransfer());
        if (!STATUS_FAILED.equals(CogTransferJson.statusOf(cog))) {
            throw new BusinessException(400, "仅失败任务可重试");
        }
        Path output = cogOutputPath(prescriptionTaskId);
        String source = asString(cog.get("sourcePath"));
        if (!StringUtils.hasText(source)) {
            source = sourceImagePath(prescriptionTaskId).toString();
        }
        String cogTaskId = callPythonConvert(source, output.toString());
        CogTransferJson.recordSuperseded(cog, "MANUAL_RETRY_AFTER_FAILED", System.currentTimeMillis());
        cog.put("status", STATUS_PENDING);
        cog.put("progress", 0);
        cog.put("message", "重试已提交");
        cog.put("errorMessage", null);
        cog.put("cogTaskId", cogTaskId);
        cog.put("cogPath", output.toString());
        int retry = asInt(cog.get("retryCount"), 0);
        cog.put("retryCount", retry + 1);
        cog.put("createTime", System.currentTimeMillis());
        cog.put("finishTime", null);
        CogTransferJson.touchUpdate(cog);
        persistCog(busi, cog);
        log.info("COG 转换重试(busi) taskId={} cogTaskId={}", prescriptionTaskId, cogTaskId);
        return toVo(busi.getId(), cog);
    }

    @Override
    public PageResult<CogTransferTaskVO> page(Integer pageNum, Integer pageSize,
                                              Long prescriptionTaskId, String status) {
        int pn = pageNum == null || pageNum < 1 ? 1 : pageNum;
        int ps = pageSize == null || pageSize < 1 ? 10 : Math.min(pageSize, 100);

        if (prescriptionTaskId != null) {
            BusiPrescriptionTask one = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
            List<CogTransferTaskVO> rows = new ArrayList<>();
            if (one != null) {
                Map<String, Object> cog = CogTransferJson.parse(objectMapper, one.getCogTransfer());
                if (!CogTransferJson.isEmpty(cog)
                        && (!StringUtils.hasText(status) || status.equals(CogTransferJson.statusOf(cog)))) {
                    rows.add(toVo(one.getId(), cog));
                }
            }
            return PageResult.success(rows, (long) rows.size());
        }

        // 拉取候选后在内存过滤（cog_transfer 状态过滤用 SQL 片段）
        LambdaQueryWrapper<BusiPrescriptionTask> wrapper = new LambdaQueryWrapper<>();
        wrapper.apply("cog_transfer IS NOT NULL AND cog_transfer::text <> '{}'::text");
        wrapper.apply("cog_transfer->>'status' IS NOT NULL");
        if (StringUtils.hasText(status)) {
            wrapper.apply("cog_transfer->>'status' = {0}", status);
        }
        wrapper.orderByDesc(BusiPrescriptionTask::getUpdateTime);
        Page<BusiPrescriptionTask> page = busiPrescriptionTaskMapper.selectPage(new Page<>(pn, ps), wrapper);
        List<CogTransferTaskVO> rows = page.getRecords().stream()
                .map(t -> toVo(t.getId(), CogTransferJson.parse(objectMapper, t.getCogTransfer())))
                .filter(Objects::nonNull)
                .collect(Collectors.toList());
        return PageResult.success(rows, page.getTotal());
    }

    @Override
    public void deleteByTaskId(Long prescriptionTaskId) {
        if (prescriptionTaskId == null) {
            return;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            return;
        }
        busi.setCogTransfer("{}");
        busi.setUpdateTime(new Date());
        busiPrescriptionTaskMapper.updateById(busi);
    }

    @Override
    public Map<String, Object> previewInfo(Long prescriptionTaskId) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("cogStatus", "none");
        out.put("cogProgress", 0);
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            return out;
        }
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, busi.getCogTransfer());
        if (CogTransferJson.isEmpty(cog)) {
            return out;
        }
        String st = CogTransferJson.statusOf(cog);
        out.put("cogStatus", st);
        out.put("cogProgress", asInt(cog.get("progress"), 0));
        out.put("cogMessage", asString(cog.get("message")));
        if (STATUS_FAILED.equals(st)) {
            out.put("cogError", asString(cog.get("errorMessage")));
        }
        if (STATUS_SUCCESS.equals(st)) {
            out.put("cogUrl", "/business/busi/prescription-task/" + prescriptionTaskId + "/input/cog");
            Map<String, Object> meta = new LinkedHashMap<>();
            meta.put("bbox", parseBbox(asString(cog.get("bbox"))));
            meta.put("width", asInt(cog.get("width"), null));
            meta.put("height", asInt(cog.get("height"), null));
            meta.put("crs", asString(cog.get("crs")));
            meta.put("cogSize", asLong(cog.get("cogSize")));
            out.put("cogMeta", meta);
        }
        return out;
    }

    @Override
    public Path requireReadyCogFile(Long prescriptionTaskId) {
        if (prescriptionTaskId == null) {
            throw new BusinessException(400, "任务 ID 无效");
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            throw new BusinessException(404, "任务不存在");
        }
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, busi.getCogTransfer());
        if (!STATUS_SUCCESS.equals(CogTransferJson.statusOf(cog))) {
            throw new BusinessException(404, "输入影像 COG 尚未生成，请等待转换完成");
        }
        String cogPath = asString(cog.get("cogPath"));
        if (!StringUtils.hasText(cogPath)) {
            throw new BusinessException(404, "输入影像 COG 路径缺失");
        }
        Path cogFile = Paths.get(cogPath).toAbsolutePath().normalize();
        if (!Files.isRegularFile(cogFile)) {
            throw new BusinessException(404, "输入影像 COG 文件不存在：" + cogFile);
        }
        return cogFile;
    }

    private void persistCog(BusiPrescriptionTask busi, Map<String, Object> cog) {
        busi.setCogTransfer(CogTransferJson.write(objectMapper, cog));
        busi.setUpdateTime(new Date());
        busiPrescriptionTaskMapper.updateById(busi);
    }

    private boolean persistCogIfCurrent(BusiPrescriptionTask busi, Map<String, Object> cog,
                                        String expectedCogTaskId) {
        String json = CogTransferJson.write(objectMapper, cog);
        String fingerprint = asString(cog.get("sourceFingerprint"));
        int changed = busiPrescriptionTaskMapper.updateCogIfCurrent(
                busi.getId(), expectedCogTaskId, fingerprint, json);
        if (changed != 1) {
            log.warn("operation=COG_STATUS_SYNC outcome=STALE_RESULT_IGNORED taskId={} oldCogTaskId={} fileRole={} cogPurpose={}",
                    busi.getId(), expectedCogTaskId, cog.get("fileRole"), cog.get("cogPurpose"));
            return false;
        }
        busi.setCogTransfer(json);
        busi.setUpdateTime(new Date());
        return true;
    }

    private BusiPrescriptionTask requireBusi(Long id) {
        if (id == null) {
            throw new BusinessException(400, "任务 ID 无效");
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(id);
        if (busi == null) {
            throw new BusinessException(404, "任务不存在");
        }
        return busi;
    }

    private CogTransferTaskVO toVo(Long prescriptionTaskId, Map<String, Object> cog) {
        if (CogTransferJson.isEmpty(cog)) {
            return null;
        }
        CogTransferTaskVO vo = new CogTransferTaskVO();
        vo.setId(prescriptionTaskId);
        vo.setPrescriptionTaskId(prescriptionTaskId);
        vo.setStatus(CogTransferJson.statusOf(cog));
        vo.setProgress(asInt(cog.get("progress"), 0));
        vo.setMessage(asString(cog.get("message")));
        vo.setErrorMessage(asString(cog.get("errorMessage")));
        vo.setRetryCount(asInt(cog.get("retryCount"), 0));
        vo.setCogTaskId(asString(cog.get("cogTaskId")));
        vo.setSourcePath(asString(cog.get("sourcePath")));
        vo.setCogPath(asString(cog.get("cogPath")));
        vo.setCogSize(asLong(cog.get("cogSize")));
        vo.setBbox(asString(cog.get("bbox")));
        vo.setWidth(asInt(cog.get("width"), null));
        vo.setHeight(asInt(cog.get("height"), null));
        vo.setCrs(asString(cog.get("crs")));
        vo.setCreateTime(formatTs(cog.get("createTime")));
        vo.setUpdateTime(formatTs(cog.get("updateTime")));
        vo.setFinishTime(formatTs(cog.get("finishTime")));
        return vo;
    }

    private static String formatTs(Object raw) {
        if (raw == null) {
            return null;
        }
        if (raw instanceof Number n) {
            return TS_FMT.format(Instant.ofEpochMilli(n.longValue()));
        }
        String s = String.valueOf(raw);
        if (s.matches("\\d{10,13}")) {
            long v = Long.parseLong(s);
            if (s.length() <= 10) {
                v *= 1000L;
            }
            return TS_FMT.format(Instant.ofEpochMilli(v));
        }
        return s;
    }

    private String callPythonConvert(String inputPath, String outputPath) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("input_path", inputPath);
        body.put("output_path", outputPath);
        Map<String, Object> resp = prescriptionRgbWebClient.post()
                .uri("/cog/convert")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(body)
                .retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                })
                .block(Duration.ofMillis(Math.max(30_000L, prescriptionAlgorithmConfig.getReadTimeoutMs())));
        if (resp == null) {
            throw new BusinessException(502, "COG 转换提交失败：算法服务无响应");
        }
        Map<String, Object> data = asMap(resp.get("data"));
        String cogTaskId = data == null ? null : asString(data.get("cog_task_id"));
        if (!StringUtils.hasText(cogTaskId)) {
            throw new BusinessException(502, "COG 转换提交失败：" + resp.get("msg"));
        }
        return cogTaskId;
    }

    private Path sourceImagePath(Long taskId) {
        return Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize()
                .resolve(String.valueOf(taskId)).resolve("image.tif");
    }

    private Path cogOutputPath(Long taskId) {
        return Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize()
                .resolve(String.valueOf(taskId))
                .resolve("input_cog-" + java.util.UUID.randomUUID().toString().replace("-", "") + ".tif");
    }

    private static String encodePath(String path) {
        if (!StringUtils.hasText(path)) {
            return "";
        }
        return java.net.URLEncoder.encode(path, java.nio.charset.StandardCharsets.UTF_8);
    }

    private static List<Double> parseBbox(String bbox) {
        if (!StringUtils.hasText(bbox)) {
            return null;
        }
        try {
            String[] parts = bbox.split(",");
            if (parts.length >= 4) {
                return List.of(Double.parseDouble(parts[0]), Double.parseDouble(parts[1]),
                        Double.parseDouble(parts[2]), Double.parseDouble(parts[3]));
            }
        } catch (NumberFormatException ignored) {
        }
        return null;
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asMap(Object value) {
        if (value instanceof Map<?, ?> map) {
            Map<String, Object> out = new LinkedHashMap<>();
            map.forEach((k, v) -> out.put(String.valueOf(k), v));
            return out;
        }
        return null;
    }

    private static String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private static Integer asInt(Object value, Integer fallback) {
        if (value instanceof Number n) {
            return n.intValue();
        }
        if (value != null) {
            try {
                return Integer.parseInt(String.valueOf(value));
            } catch (NumberFormatException ignored) {
            }
        }
        return fallback;
    }

    private static Long asLong(Object value) {
        if (value instanceof Number n) {
            return n.longValue();
        }
        if (value != null) {
            try {
                return Long.parseLong(String.valueOf(value));
            } catch (NumberFormatException ignored) {
            }
        }
        return null;
    }
}
