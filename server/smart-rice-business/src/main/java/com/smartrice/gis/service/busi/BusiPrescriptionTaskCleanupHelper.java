package com.smartrice.gis.service.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.prescription.PrescriptionAlgorithmRunCleanupHelper;
import com.smartrice.gis.service.prescription.PrescriptionArtifactStorageHelper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.time.Duration;
import java.util.Map;

/**
 * busi 处方任务删除外部资源编排（MinIO + 共享盘 + 算法/WMS），全部 best-effort。
 */
@Slf4j
public final class BusiPrescriptionTaskCleanupHelper {

    private static final Duration TIMEOUT = Duration.ofSeconds(45);

    private BusiPrescriptionTaskCleanupHelper() {
    }

    public static Summary cleanupExternal(BusiPrescriptionTask entity,
                                          String uploadTempDir,
                                          RustFsObjectService rustFsObjectService,
                                          WebClient satelliteWebClient,
                                          WebClient rgbWebClient,
                                          ObjectMapper objectMapper) {
        Summary summary = new Summary();
        if (entity == null || entity.getId() == null) {
            summary.skipped = "no_entity";
            return summary;
        }
        Long taskId = entity.getId();

        // 先卸 WMS / 清算法账本，再删对象与磁盘，避免 GeoServer 占用 GeoTIFF 导致目录删不掉
        String mode = entity.getAlgorithmMode();
        if (BusiAlgorithmModeEnum.SATELLITE.getCode().equals(mode)) {
            summary.run = deleteBusiPlatformTaskBestEffort(satelliteWebClient, taskId);
        } else if (BusiAlgorithmModeEnum.RGB.getCode().equals(mode)) {
            summary.run = PrescriptionAlgorithmRunCleanupHelper.deleteAlgorithmRunBestEffort(
                    satelliteWebClient,
                    rgbWebClient,
                    mode,
                    entity.getAlgorithmTaskId(),
                    entity.getAlgorithmRunId() == null ? null : String.valueOf(entity.getAlgorithmRunId()),
                    entity.getArtifactManifest(),
                    entity.getResultJson(),
                    objectMapper,
                    taskId);
        } else {
            summary.runSkipped = "mode_no_cleanup:" + mode;
            log.info("busi 任务算法清理跳过：模式未接入 taskId={} mode={}", taskId, mode);
        }

        summary.artifact = PrescriptionArtifactStorageHelper.deleteUploadedObjects(
                rustFsObjectService,
                objectMapper,
                taskId,
                entity.getArtifactManifest(),
                entity.getZipPackage(),
                entity.getArchiveManifest(),
                entity.getCogTransfer());

        summary.disk = BusiPrescriptionTaskLocalCleanupHelper.deleteTaskHome(uploadTempDir, taskId);

        log.info("busi 任务外部清理完成 taskId={} uploadTempDir={} diskHome={} artifactFail={} diskFail={} runFail={} runSkipped={}",
                taskId,
                uploadTempDir,
                summary.disk != null ? summary.disk.targetHome : null,
                summary.artifact != null && summary.artifact.hasFailures(),
                summary.disk != null && summary.disk.hasFailures(),
                summary.run != null && summary.run.hasFailures(),
                summary.runSkipped);
        return summary;
    }

    static PrescriptionAlgorithmRunCleanupHelper.CleanupSummary deleteBusiPlatformTaskBestEffort(
            WebClient satelliteWebClient, Long taskId) {
        PrescriptionAlgorithmRunCleanupHelper.CleanupSummary summary =
                new PrescriptionAlgorithmRunCleanupHelper.CleanupSummary();
        if (satelliteWebClient == null || taskId == null) {
            summary.skipped = "no_web_client";
            return summary;
        }
        String idText = String.valueOf(taskId);
        summary.candidates.add(idText);
        try {
            Map<String, Object> body = satelliteWebClient.delete()
                    .uri("/api/busi/platform-tasks/{id}?force=true", idText)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block(TIMEOUT);
            summary.deletedRunIds.add(idText);
            log.info("busi platform-task 算法清理成功 taskId={} respKeys={}",
                    taskId, body == null ? java.util.List.of() : body.keySet());
        } catch (WebClientResponseException e) {
            int status = e.getStatusCode().value();
            if (status == 404) {
                summary.deletedRunIds.add(idText);
                log.info("busi platform-task 清理 404（按已清理） taskId={}", taskId);
            } else {
                summary.failedRunIds.add(idText);
                log.warn("operation=BUSI_PLATFORM_TASK_CLEANUP outcome=DOWNSTREAM_REJECTED taskId={} status={}",
                        taskId, status);
            }
        } catch (Exception e) {
            summary.failedRunIds.add(idText);
            log.warn("operation=BUSI_PLATFORM_TASK_CLEANUP outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
        return summary;
    }

    public static final class Summary {
        public PrescriptionArtifactStorageHelper.CleanupSummary artifact;
        public BusiPrescriptionTaskLocalCleanupHelper.CleanupSummary disk;
        public PrescriptionAlgorithmRunCleanupHelper.CleanupSummary run;
        public String runSkipped;
        public String skipped;
    }
}
