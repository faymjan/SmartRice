package com.smartrice.gis.models.vo;

import lombok.Data;

import java.io.Serializable;

/**
 * COG 转换台账视图（来自 busi_prescription_task.cog_transfer；id=prescriptionTaskId）。
 */
@Data
public class CogTransferTaskVO implements Serializable {
    private Long id;
    private Long prescriptionTaskId;
    private String status;
    private Integer progress;
    private String message;
    private String errorMessage;
    private Integer retryCount;
    private String cogTaskId;
    private String sourcePath;
    private String cogPath;
    private Long cogSize;
    private String bbox;
    private Integer width;
    private Integer height;
    private String crs;
    private String createTime;
    private String updateTime;
    private String finishTime;
}
