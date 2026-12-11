package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.service.prescription.CogTransferJson;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.Date;
import java.util.Map;
import java.util.UUID;

/** Durable COG reservation: commit identity before the external Python accept call. */
@Slf4j
@Service
public class CogRegistrationLedger {
    public enum Outcome { SUBMITTED, REUSED, WAITING_FOR_COMMITTED_IMAGE, SOURCE_MISSING, TASK_MISSING }
    public record Reservation(Outcome outcome, Long taskId, String sourcePath, String outputPath, String claimId) {
        static Reservation outcome(Outcome value, Long taskId) {
            return new Reservation(value, taskId, null, null, null);
        }
    }

    private static final String FILE_ROLE = BusiFileRoleEnum.IMAGE.getCode();
    private static final String PURPOSE = "INPUT_COG";

    @Resource private BusiPrescriptionTaskMapper taskMapper;
    @Resource private BusiPrescriptionTaskFileMapper fileMapper;
    @Resource private PrescriptionAlgorithmConfig config;
    @Resource private ObjectMapper objectMapper;

    @Transactional(rollbackFor = Exception.class, propagation = Propagation.REQUIRES_NEW)
    public Reservation reserve(Long taskId) {
        if (taskId == null || taskMapper.lockForCogRegistration(taskId) == null) {
            return Reservation.outcome(Outcome.TASK_MISSING, taskId);
        }
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null) return Reservation.outcome(Outcome.TASK_MISSING, taskId);
        Path source = sourcePath(taskId);
        if (!Files.isRegularFile(source)) return Reservation.outcome(Outcome.SOURCE_MISSING, taskId);
        BusiPrescriptionTaskFile file = fileMapper.selectOne(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getFileRole, FILE_ROLE)
                .orderByDesc(BusiPrescriptionTaskFile::getCreateTime).last("LIMIT 1"));
        if (file == null || file.getId() == null || file.getFileSize() == null ||
                !StringUtils.hasText(file.getStoragePath()) ||
                !source.equals(Paths.get(file.getStoragePath()).toAbsolutePath().normalize())) {
            return Reservation.outcome(Outcome.WAITING_FOR_COMMITTED_IMAGE, taskId);
        }
        long size;
        long modified;
        try {
            size = Files.size(source);
            modified = Files.getLastModifiedTime(source).toMillis();
        } catch (Exception e) {
            return Reservation.outcome(Outcome.SOURCE_MISSING, taskId);
        }
        if (size <= 0 || size != file.getFileSize()) {
            log.debug("operation=ENSURE_COG outcome=WAIT_SIZE_MATCH taskId={} fileRole={} committedSize={} actualSize={}",
                    taskId, FILE_ROLE, file.getFileSize(), size);
            return Reservation.outcome(Outcome.WAITING_FOR_COMMITTED_IMAGE, taskId);
        }
        String fingerprint = fingerprint(taskId, file.getId(), size, modified, source);
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, task.getCogTransfer());
        String status = CogTransferJson.statusOf(cog);
        String oldFingerprint = asString(cog.get("sourceFingerprint"));
        String oldSource = asString(cog.get("sourcePath"));
        boolean sameSource = fingerprint.equals(oldFingerprint)
                || (!StringUtils.hasText(oldFingerprint) && source.toString().equals(oldSource));
        boolean active = CogTransferJson.STATUS_REGISTERING.equals(status)
                || CogTransferJson.STATUS_INDETERMINATE.equals(status)
                || CogTransferJson.STATUS_PENDING.equals(status)
                || CogTransferJson.STATUS_RUNNING.equals(status);
        if (sameSource && (active || CogTransferJson.STATUS_SUCCESS.equals(status))) {
            log.info("operation=ENSURE_COG outcome=REUSED taskId={} status={} fileRole={} cogPurpose={} cogTaskId={} claimId={}",
                    taskId, status, FILE_ROLE, PURPOSE, cog.get("cogTaskId"), cog.get("claimId"));
            return Reservation.outcome(Outcome.REUSED, taskId);
        }
        if (active) {
            throw new BusinessException(409, "输入影像已变化，但旧 COG attempt 尚未终止；拒绝并发覆盖");
        }

        long now = System.currentTimeMillis();
        CogTransferJson.recordSuperseded(cog, "ENSURE_COG_NEW_SOURCE_OR_FAILED", now);
        String claimId = UUID.randomUUID().toString().replace("-", "");
        Path output = source.getParent().resolve("input_cog-" + claimId + ".tif");
        cog.put("status", CogTransferJson.STATUS_REGISTERING);
        cog.put("progress", 0);
        cog.put("message", "COG 任务正在提交");
        cog.put("errorMessage", null);
        cog.put("cogTaskId", null);
        cog.put("claimId", claimId);
        cog.put("sourcePath", source.toString());
        cog.put("cogPath", output.toString());
        cog.put("sourceFileId", file.getId());
        cog.put("sourceFingerprint", fingerprint);
        cog.put("fileRole", FILE_ROLE);
        cog.put("cogPurpose", PURPOSE);
        cog.put("createTime", now);
        cog.put("finishTime", null);
        CogTransferJson.touchUpdate(cog);
        persist(task, cog);
        log.info("operation=ENSURE_COG outcome=RESERVED taskId={} fileRole={} cogPurpose={} sourceFileId={} sourceFingerprint={} claimId={}",
                taskId, FILE_ROLE, PURPOSE, file.getId(), fingerprint, claimId);
        return new Reservation(Outcome.SUBMITTED, taskId, source.toString(), output.toString(), claimId);
    }

    @Transactional(rollbackFor = Exception.class, propagation = Propagation.REQUIRES_NEW)
    public boolean confirm(Reservation claim, String cogTaskId) {
        if (claim == null || !StringUtils.hasText(cogTaskId) ||
                taskMapper.lockForCogRegistration(claim.taskId()) == null) return false;
        BusiPrescriptionTask task = taskMapper.selectById(claim.taskId());
        if (task == null) return false;
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, task.getCogTransfer());
        if (!claim.claimId().equals(asString(cog.get("claimId"))) ||
                !CogTransferJson.STATUS_REGISTERING.equals(CogTransferJson.statusOf(cog))) return false;
        cog.put("cogTaskId", cogTaskId);
        cog.put("status", CogTransferJson.STATUS_PENDING);
        cog.put("message", "已提交转换");
        CogTransferJson.touchUpdate(cog);
        persist(task, cog);
        log.info("operation=ENSURE_COG outcome=CONFIRMED taskId={} fileRole={} cogPurpose={} claimId={} cogTaskId={}",
                claim.taskId(), FILE_ROLE, PURPOSE, claim.claimId(), cogTaskId);
        return true;
    }

    @Transactional(rollbackFor = Exception.class, propagation = Propagation.REQUIRES_NEW)
    public void markIndeterminate(Reservation claim, String errorClass) {
        if (claim == null || taskMapper.lockForCogRegistration(claim.taskId()) == null) return;
        BusiPrescriptionTask task = taskMapper.selectById(claim.taskId());
        if (task == null) return;
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, task.getCogTransfer());
        if (!claim.claimId().equals(asString(cog.get("claimId"))) ||
                !CogTransferJson.STATUS_REGISTERING.equals(CogTransferJson.statusOf(cog))) return;
        cog.put("status", CogTransferJson.STATUS_INDETERMINATE);
        cog.put("errorClass", "COG_SUBMISSION_IDENTITY_UNKNOWN");
        cog.put("lastSyncError", errorClass);
        cog.put("message", "COG 提交结果不确定，禁止重复提交");
        cog.put("indeterminateAt", System.currentTimeMillis());
        CogTransferJson.touchUpdate(cog);
        persist(task, cog);
    }

    /** No automatic resubmit: wait beyond the bounded Python worker deadline, then fail closed. */
    @Transactional(rollbackFor = Exception.class, propagation = Propagation.REQUIRES_NEW)
    public boolean expireIndeterminate(Long taskId) {
        if (taskId == null || taskMapper.lockForCogRegistration(taskId) == null) return false;
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null) return false;
        Map<String, Object> cog = CogTransferJson.parse(objectMapper, task.getCogTransfer());
        String status = CogTransferJson.statusOf(cog);
        if (!CogTransferJson.STATUS_REGISTERING.equals(status) &&
                !CogTransferJson.STATUS_INDETERMINATE.equals(status)) return false;
        Long created = asLong(cog.get("createTime"));
        long deadline = Math.max(1L, config.getCogRunningTimeoutMs()) + 60_000L;
        if (created != null && System.currentTimeMillis() - created < deadline) return false;
        cog.put("status", CogTransferJson.STATUS_FAILED);
        cog.put("errorClass", "COG_SUBMISSION_IDENTITY_UNKNOWN");
        cog.put("errorMessage", "COG 提交身份在有界期限内未确认；已阻断自动重提交");
        cog.put("message", "转换失败");
        cog.put("finishTime", System.currentTimeMillis());
        CogTransferJson.touchUpdate(cog);
        persist(task, cog);
        log.warn("operation=ENSURE_COG outcome=INDETERMINATE_EXPIRED taskId={} claimId={} fileRole={} cogPurpose={}",
                taskId, cog.get("claimId"), FILE_ROLE, PURPOSE);
        return true;
    }

    private void persist(BusiPrescriptionTask task, Map<String, Object> cog) {
        task.setCogTransfer(CogTransferJson.write(objectMapper, cog));
        task.setUpdateTime(new Date());
        if (taskMapper.updateById(task) != 1) throw new IllegalStateException("Durable COG claim update failed.");
    }

    private Path sourcePath(Long taskId) {
        return Paths.get(config.getUploadTempDir()).toAbsolutePath().normalize()
                .resolve(String.valueOf(taskId)).resolve("image.tif");
    }

    private static String fingerprint(Long taskId, Long fileId, long size, long modified, Path source) {
        String identity = taskId + "|" + FILE_ROLE + "|" + PURPOSE + "|" + fileId + "|" + size + "|" +
                modified + "|" + source;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(identity.getBytes(StandardCharsets.UTF_8));
            return java.util.HexFormat.of().formatHex(digest);
        } catch (Exception e) { throw new IllegalStateException("COG source fingerprint unavailable", e); }
    }

    private static String asString(Object value) { return value == null ? null : String.valueOf(value); }
    private static Long asLong(Object value) {
        if (value instanceof Number number) return number.longValue();
        if (value == null) return null;
        try { return Long.parseLong(String.valueOf(value)); }
        catch (NumberFormatException e) { return null; }
    }
}
