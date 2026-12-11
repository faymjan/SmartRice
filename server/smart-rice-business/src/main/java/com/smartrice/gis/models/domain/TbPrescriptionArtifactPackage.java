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

@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName("tb_prescription_artifact_package")
public class TbPrescriptionArtifactPackage implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("prescription_task_id")
    private Long prescriptionTaskId;

    @TableField("artifact_type")
    private String artifactType;

    @TableField("algorithm_run_id")
    private Long algorithmRunId;

    @TableField("bucket")
    private String bucket;

    @TableField("object_key")
    private String objectKey;

    @TableField("status")
    private String status;

    @TableField("size_bytes")
    private Long sizeBytes;

    @TableField("etag")
    private String etag;

    @TableField("content_type")
    private String contentType;

    @TableField("job_id")
    private String jobId;

    @TableField("error_message")
    private String errorMessage;

    @TableField("created_time")
    private Date createdTime;

    @TableField("updated_time")
    private Date updatedTime;

    @TableField("ready_time")
    private Date readyTime;
}
