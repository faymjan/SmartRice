package com.smartrice.gis.service.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import com.smartrice.gis.service.RustFsObjectService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

/**
 * 根据 cleanup job 快照执行外部资源清理（复用 CleanupHelper）。
 */
@Slf4j
@Component
public class BusiTaskCleanupExecutor {

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Resource
    private ObjectMapper objectMapper;

    @Resource(name = "prescriptionSatelliteWebClient")
    private WebClient prescriptionSatelliteWebClient;

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    public void execute(BusiTaskCleanupJob job) {
        if (job == null) {
            return;
        }
        BusiPrescriptionTask task = BusiTaskCleanupSnapshotBuilder.toTransientTask(objectMapper, job.getSnapshot());
        String uploadTempDir = BusiTaskCleanupSnapshotBuilder.uploadTempDirOf(objectMapper, job.getSnapshot());
        log.info("busi cleanup execute start jobId={} taskId={} mode={}",
                job.getId(), task.getId(), task.getAlgorithmMode());
        BusiPrescriptionTaskCleanupHelper.Summary summary = BusiPrescriptionTaskCleanupHelper.cleanupExternal(
                task,
                uploadTempDir,
                rustFsObjectService,
                prescriptionSatelliteWebClient,
                prescriptionRgbWebClient,
                objectMapper);
        boolean fail = (summary.artifact != null && summary.artifact.hasFailures())
                || (summary.disk != null && summary.disk.hasFailures())
                || (summary.run != null && summary.run.hasFailures());
        // 磁盘仍存在视为失败（WMS/MinIO best-effort 失败不单独判定为硬失败，避免永久卡死；
        // 若盘删失败则明确失败以便重试）
        if (summary.disk != null && summary.disk.targetHome != null
                && summary.disk.hasFailures()) {
            throw new IllegalStateException("disk cleanup incomplete: " + summary.disk.failedPaths);
        }
        if (summary.disk != null && "path_escape".equals(summary.disk.skipped)) {
            throw new IllegalStateException("disk cleanup path_escape");
        }
        log.info("busi cleanup execute done jobId={} softFailFlags={}", job.getId(), fail);
    }
}
