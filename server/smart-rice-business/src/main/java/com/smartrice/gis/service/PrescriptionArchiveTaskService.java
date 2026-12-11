package com.smartrice.gis.service;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.domain.TbPrescriptionArchiveTask;

import java.util.List;
import java.util.Map;

/**
 * 处方异步归档台账服务：success 后登记归档项，异步上传 MinIO，失败自动重试，运维可手动重试/取消。
 */
public interface PrescriptionArchiveTaskService {

    String TYPE_INPUT_IMAGE = "input_image";
    String TYPE_PRESCRIPTION_TIF = "prescription_tif";
    String TYPE_PREVIEW_TIF = "preview_tif";
    String TYPE_ANALYSIS_PDF = "analysis_pdf";
    String TYPE_THEMATIC = "thematic_";

    String SOURCE_LOCAL_PATH = "local_path";
    String SOURCE_ALGORITHM_REL = "algorithm_rel";

    String STATUS_PENDING = "pending";
    String STATUS_RUNNING = "running";
    String STATUS_SUCCESS = "success";
    String STATUS_FAILED = "failed";
    String STATUS_CANCELLED = "cancelled";

    /** success 后登记归档项（幂等 upsert：task+type 唯一；已存在且 failed 时重置为 pending） */
    void enqueueBatch(Long taskId, String prescriptionRel, String previewRel, String taskDir);

    /** 运维手动重试（failed/cancelled → pending） */
    TbPrescriptionArchiveTask retry(Long archiveTaskId);

    /** 运维手动取消（pending/running → cancelled） */
    void cancel(Long archiveTaskId);

    PageResult<TbPrescriptionArchiveTask> page(Integer pageNum, Integer pageSize,
                                               Long prescriptionTaskId, String archiveType, String status);

    /** 某处方任务归档汇总：archiveStatus + 计数 + 明细 */
    Map<String, Object> summary(Long prescriptionTaskId);

    /** 删除任务时清理归档台账 */
    void deleteByTaskId(Long prescriptionTaskId);

    /** 定时扫描 pending 并提交执行（@Scheduled） */
    void scanAndExecute();
}
