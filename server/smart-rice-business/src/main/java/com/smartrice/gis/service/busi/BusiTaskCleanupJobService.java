package com.smartrice.gis.service.busi;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import com.smartrice.gis.models.vo.busi.BusiTaskCleanupJobVO;

public interface BusiTaskCleanupJobService {

    Long enqueueFromTask(BusiPrescriptionTask entity, String uploadTempDir);

    /** 认领一条 pending → running；无则 null */
    BusiTaskCleanupJob claimNextPending();

    void markSucceeded(Long jobId);

    void markFailedOrRetry(Long jobId, String error);

    void retryFailed(Long jobId);

    PageResult<BusiTaskCleanupJobVO> page(String status, String taskId, int pageNum, int pageSize);
}
