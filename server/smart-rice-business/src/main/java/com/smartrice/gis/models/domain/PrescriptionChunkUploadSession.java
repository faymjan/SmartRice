package com.smartrice.gis.models.domain;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * RGB 本地分片上传会话（目标 = Java 本地盘，不再经 MinIO）。
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionChunkUploadSession implements Serializable {

    private Long uploadSessionId;
    private Long taskId;
    private String originalName;
    private Long fileSize;
    private Integer partSize;
    private Integer partCount;
    private String contentType;
    private String status;
    private String expireAt;
    /** busi file_role：image | image_r | image_g | image_re | image_nir */
    private String fileRole;
}
