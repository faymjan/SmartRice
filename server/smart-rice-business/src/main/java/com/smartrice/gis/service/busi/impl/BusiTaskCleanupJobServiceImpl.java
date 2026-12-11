package com.smartrice.gis.service.busi.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiTaskCleanupJobMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import com.smartrice.gis.models.enums.busi.BusiCleanupJobStatusEnum;
import com.smartrice.gis.models.vo.busi.BusiTaskCleanupJobVO;
import com.smartrice.gis.service.busi.BusiTaskCleanupJobService;
import com.smartrice.gis.service.busi.BusiTaskCleanupSnapshotBuilder;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Slf4j
@Service
public class BusiTaskCleanupJobServiceImpl implements BusiTaskCleanupJobService {

    @Resource
    private BusiTaskCleanupJobMapper jobMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Override
    public Long enqueueFromTask(BusiPrescriptionTask entity, String uploadTempDir) {
        if (entity == null || entity.getId() == null) {
            throw new BusinessException(400, "清理入队缺少任务");
        }
        Map<String, Object> snap = BusiTaskCleanupSnapshotBuilder.build(entity, uploadTempDir);
        BusiTaskCleanupJob job = new BusiTaskCleanupJob();
        job.setTaskId(entity.getId());
        job.setAlgorithmMode(entity.getAlgorithmMode() == null ? "" : entity.getAlgorithmMode());
        job.setStatus(BusiCleanupJobStatusEnum.PENDING.getCode());
        job.setAttempt(0);
        job.setMaxAttempt(3);
        job.setSnapshot(BusiTaskCleanupSnapshotBuilder.toJson(objectMapper, snap));
        job.setLastError("");
        Date now = new Date();
        job.setCreatedTime(now);
        job.setUpdatedTime(now);
        jobMapper.insert(job);
        log.info("busi cleanup job enqueued jobId={} taskId={} mode={}",
                job.getId(), entity.getId(), job.getAlgorithmMode());
        return job.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public BusiTaskCleanupJob claimNextPending() {
        List<Long> ids = jobMapper.selectPendingIdsForUpdate(1);
        if (ids == null || ids.isEmpty()) {
            return null;
        }
        Long id = ids.get(0);
        int n = jobMapper.claimPendingById(id);
        if (n == 0) {
            return null;
        }
        return jobMapper.selectById(id);
    }

    @Override
    public void markSucceeded(Long jobId) {
        BusiTaskCleanupJob patch = new BusiTaskCleanupJob();
        patch.setId(jobId);
        patch.setStatus(BusiCleanupJobStatusEnum.SUCCEEDED.getCode());
        patch.setLastError("");
        Date now = new Date();
        patch.setUpdatedTime(now);
        patch.setFinishedTime(now);
        jobMapper.updateById(patch);
    }

    @Override
    public void markFailedOrRetry(Long jobId, String error) {
        BusiTaskCleanupJob current = jobMapper.selectById(jobId);
        if (current == null) {
            return;
        }
        int attempt = current.getAttempt() == null ? 1 : current.getAttempt();
        int max = current.getMaxAttempt() == null ? 3 : current.getMaxAttempt();
        String msg = stableErrorClass(error);
        BusiTaskCleanupJob patch = new BusiTaskCleanupJob();
        patch.setId(jobId);
        patch.setLastError(msg);
        patch.setUpdatedTime(new Date());
        if (attempt >= max) {
            patch.setStatus(BusiCleanupJobStatusEnum.FAILED.getCode());
            patch.setFinishedTime(new Date());
            log.warn("busi cleanup job failed permanently jobId={} taskId={} attempt={} err={}",
                    jobId, current.getTaskId(), attempt, msg);
        } else {
            patch.setStatus(BusiCleanupJobStatusEnum.PENDING.getCode());
            log.warn("busi cleanup job retry later jobId={} taskId={} attempt={} err={}",
                    jobId, current.getTaskId(), attempt, msg);
        }
        jobMapper.updateById(patch);
    }

    private String stableErrorClass(String value) {
        if (value != null && value.matches("[A-Za-z][A-Za-z0-9_.$-]{0,127}")) {
            return value;
        }
        return "CLEANUP_FAILURE";
    }

    @Override
    public void retryFailed(Long jobId) {
        BusiTaskCleanupJob current = jobMapper.selectById(jobId);
        if (current == null) {
            throw new BusinessException(404, "清理任务不存在");
        }
        if (!BusiCleanupJobStatusEnum.FAILED.getCode().equals(current.getStatus())) {
            throw new BusinessException(409, "仅 failed 状态可重试");
        }
        BusiTaskCleanupJob patch = new BusiTaskCleanupJob();
        patch.setId(jobId);
        patch.setStatus(BusiCleanupJobStatusEnum.PENDING.getCode());
        patch.setLastError("");
        patch.setFinishedTime(null);
        patch.setUpdatedTime(new Date());
        jobMapper.updateById(patch);
    }

    @Override
    public PageResult<BusiTaskCleanupJobVO> page(String status, String taskId, int pageNum, int pageSize) {
        int pn = pageNum < 1 ? 1 : pageNum;
        int ps = pageSize < 1 ? 10 : Math.min(pageSize, 100);
        LambdaQueryWrapper<BusiTaskCleanupJob> qw = new LambdaQueryWrapper<>();
        if (StringUtils.hasText(status)) {
            qw.eq(BusiTaskCleanupJob::getStatus, status.trim());
        }
        if (StringUtils.hasText(taskId)) {
            try {
                qw.eq(BusiTaskCleanupJob::getTaskId, Long.valueOf(taskId.trim()));
            } catch (NumberFormatException e) {
                return PageResult.success(List.of(), 0L);
            }
        }
        qw.orderByDesc(BusiTaskCleanupJob::getCreatedTime);
        Page<BusiTaskCleanupJob> page = jobMapper.selectPage(new Page<>(pn, ps), qw);
        List<BusiTaskCleanupJobVO> rows = page.getRecords().stream().map(this::toVo).collect(Collectors.toList());
        return PageResult.success(rows, page.getTotal());
    }

    private BusiTaskCleanupJobVO toVo(BusiTaskCleanupJob job) {
        BusiTaskCleanupJobVO vo = new BusiTaskCleanupJobVO();
        vo.setId(job.getId() == null ? null : String.valueOf(job.getId()));
        vo.setTaskId(job.getTaskId() == null ? null : String.valueOf(job.getTaskId()));
        vo.setAlgorithmMode(job.getAlgorithmMode());
        vo.setStatus(job.getStatus());
        vo.setAttempt(job.getAttempt());
        vo.setMaxAttempt(job.getMaxAttempt());
        vo.setLastError(job.getLastError());
        vo.setSnapshot(job.getSnapshot());
        vo.setCreatedTime(job.getCreatedTime());
        vo.setUpdatedTime(job.getUpdatedTime());
        vo.setStartedTime(job.getStartedTime());
        vo.setFinishedTime(job.getFinishedTime());
        return vo;
    }
}
