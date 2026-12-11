package com.smartrice.gis.service.prescription;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.PrescriptionTaskStatusEnum;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Date;
import java.util.List;

/**
 * Background maintenance: fail busi prescription tasks stuck in {@code running} beyond timeout.
 */
@Slf4j
@Service
public class PrescriptionTaskMaintenanceService {

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    public int scanRunningTimeouts() {
        if (!prescriptionAlgorithmConfig.isTimeoutScanEnabled()) {
            return 0;
        }
        Date threshold = new Date(System.currentTimeMillis() - prescriptionAlgorithmConfig.getRunningTimeoutMs());
        LambdaQueryWrapper<BusiPrescriptionTask> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(BusiPrescriptionTask::getStatus, PrescriptionTaskStatusEnum.RUNNING.getCode())
                .and(w -> w.isNotNull(BusiPrescriptionTask::getAnalyzeStartTime)
                        .lt(BusiPrescriptionTask::getAnalyzeStartTime, threshold)
                        .or()
                        .isNull(BusiPrescriptionTask::getAnalyzeStartTime)
                        .lt(BusiPrescriptionTask::getUpdateTime, threshold)
                        .or()
                        .isNull(BusiPrescriptionTask::getAnalyzeStartTime)
                        .isNull(BusiPrescriptionTask::getUpdateTime));
        List<BusiPrescriptionTask> staleTasks = busiPrescriptionTaskMapper.selectList(wrapper);
        if (staleTasks.isEmpty()) {
            return 0;
        }
        int reconciled = 0;
        for (BusiPrescriptionTask task : staleTasks) {
            try {
                if (markTimedOut(task.getId())) {
                    reconciled++;
                }
            } catch (Exception e) {
                log.warn("operation=RUNNING_TIMEOUT_RECONCILE outcome=FAILED taskId={} errorClass={}",
                        task.getId(), e.getClass().getSimpleName());
            }
        }
        if (reconciled > 0) {
            log.info("running 超时扫描完成 stale={} reconciled={}", staleTasks.size(), reconciled);
        }
        return reconciled;
    }

    @Transactional(rollbackFor = Exception.class)
    public boolean markTimedOut(Long taskId) {
        BusiPrescriptionTask task = busiPrescriptionTaskMapper.selectById(taskId);
        if (task == null || !PrescriptionTaskStatusEnum.RUNNING.getCode().equals(task.getStatus())) {
            return false;
        }
        if (!isTimedOut(task)) {
            return false;
        }
        Date now = new Date();
        task.setStatus(PrescriptionTaskStatusEnum.FAILED.getCode());
        task.setProgress(null);
        task.setProgressMessage(null);
        task.setErrorMessage("任务运行超时，已自动标记失败");
        task.setAnalyzeEndTime(now);
        task.setUpdateTime(now);
        busiPrescriptionTaskMapper.updateById(task);
        return true;
    }

    boolean isTimedOut(BusiPrescriptionTask task) {
        Date since = task.getAnalyzeStartTime() != null ? task.getAnalyzeStartTime() : task.getUpdateTime();
        if (since == null) {
            // A persisted RUNNING row without any clock identity can never be
            // proven fresh. Fail closed instead of leaving it RUNNING forever.
            return true;
        }
        return System.currentTimeMillis() - since.getTime() > prescriptionAlgorithmConfig.getRunningTimeoutMs();
    }
}
