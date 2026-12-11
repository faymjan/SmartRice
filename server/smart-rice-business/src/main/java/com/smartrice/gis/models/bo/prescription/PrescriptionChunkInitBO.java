package com.smartrice.gis.models.bo.prescription;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * RGB 本地分片上传初始化入参。
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionChunkInitBO implements Serializable {

    @NotBlank(message = "原始文件名不能为空")
    private String originalName;

    @NotNull(message = "文件大小不能为空")
    @Min(value = 1, message = "文件大小无效")
    private Long fileSize;

    private String contentType;

    private Integer partSize;

    /** 可选：busi file_role，默认 image */
    private String fileRole;
}
