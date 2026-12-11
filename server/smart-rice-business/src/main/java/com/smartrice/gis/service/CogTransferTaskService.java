package com.smartrice.gis.service;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.vo.CogTransferTaskVO;

import java.nio.file.Path;
import java.util.Map;

/**
 * 处方输入影像 COG 转换：登记 + Python 转换 + 轮询；台账主写 busi.cog_transfer（T1）。
 */
public interface CogTransferTaskService {

    String STATUS_PENDING = "pending";
    String STATUS_RUNNING = "running";
    String STATUS_SUCCESS = "success";
    String STATUS_FAILED = "failed";

    /** 分片上传 complete 后触发：登记并调 Python 转 COG（幂等） */
    void enqueue(Long prescriptionTaskId);

    /** 定时轮询 Python 转换状态并回写 busi.cog_transfer */
    void scanAndSync();

    /** 失败重试：按处方任务 ID（= 运维行 id） */
    CogTransferTaskVO retry(Long prescriptionTaskId);

    PageResult<CogTransferTaskVO> page(Integer pageNum, Integer pageSize,
                                       Long prescriptionTaskId, String status);

    /** 清空该任务 cog_transfer JSONB */
    void deleteByTaskId(Long prescriptionTaskId);

    /** 供 input-preview 组装：cogStatus/cogProgress/cogUrl/元数据 */
    Map<String, Object> previewInfo(Long prescriptionTaskId);

    /**
     * success 后的实际 COG 文件路径。
     * 可能是按 attempt 隔离的 input_cog-<claimId>.tif，也可能是「已是合格 COG」时复用的源 image.tif。
     */
    Path requireReadyCogFile(Long prescriptionTaskId);
}
