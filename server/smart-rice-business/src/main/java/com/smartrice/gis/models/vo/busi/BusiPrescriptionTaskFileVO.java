package com.smartrice.gis.models.vo.busi;

import lombok.Data;

@Data
public class BusiPrescriptionTaskFileVO {
    private Long farmId;
    private String scopeStatus;
    private String sourceCrs;
    private String scopeReason;
    private Long id;
    private Long taskId;
    private String fileRole;
    private String originalName;
    private String storagePath;
    private Long fileSize;
    private String mimeType;
}
