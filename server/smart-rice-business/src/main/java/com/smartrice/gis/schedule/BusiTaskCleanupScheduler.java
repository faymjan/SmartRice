package com.smartrice.gis.schedule;

import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import com.smartrice.gis.service.busi.BusiTaskCleanupExecutor;
import com.smartrice.gis.service.busi.BusiTaskCleanupJobService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * 扫描 busi_task_cleanup_job pending 并串行执行清理。
 */
@Slf4j
@Component
public class BusiTaskCleanupScheduler {

    @Resource
    private BusiTaskCleanupJobService busiTaskCleanupJobService;

    @Resource
    private BusiTaskCleanupExecutor busiTaskCleanupExecutor;

    @Scheduled(fixedDelayString = "${rice-algorithms.prescription.cleanup-scan-interval-ms:3000}")
    public void scanAndExecute() {
        BusiTaskCleanupJob job;
        try {
            job = busiTaskCleanupJobService.claimNextPending();
        } catch (Exception e) {
            log.warn("operation=BUSI_CLEANUP_CLAIM outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            return;
        }
        if (job == null) {
            return;
        }
        try {
            busiTaskCleanupExecutor.execute(job);
            busiTaskCleanupJobService.markSucceeded(job.getId());
        } catch (Exception e) {
            log.warn("operation=BUSI_CLEANUP outcome=FAILED jobId={} taskId={} errorClass={}",
                    job.getId(), job.getTaskId(), e.getClass().getSimpleName());
            busiTaskCleanupJobService.markFailedOrRetry(job.getId(), e.getClass().getSimpleName());
        }
    }
}
