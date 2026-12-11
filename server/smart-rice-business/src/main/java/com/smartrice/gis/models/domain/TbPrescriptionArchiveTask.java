package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

/**
 * 处方异步归档任务台账（tb_prescription_archive_task）。
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName("tb_prescription_archive_task")
public class TbPrescriptionArchiveTask implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("prescription_task_id")
    private Long prescriptionTaskId;

    @TableField("archive_type")
    private String archiveType;

    @TableField("source_type")
    private String sourceType;

    @TableField("source_path")
    private String sourcePath;

    @TableField("bucket")
    private String bucket;

    @TableField("object_key")
    private String objectKey;

    @TableField("status")
    private String status;

    @TableField("retry_count")
    private Integer retryCount;

    @TableField("max_retry")
    private Integer maxRetry;

    @TableField("next_retry_at")
    private Date nextRetryAt;

    @TableField("error_message")
    private String errorMessage;

    @TableField("started_time")
    private Date startedTime;

    @TableField("finished_time")
    private Date finishedTime;

    @TableField("created_time")
    private Date createdTime;

    @TableField("updated_time")
    private Date updatedTime;
}
