package com.smartrice.gis.models.bo.busi;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

@Data
public class BusiPrescriptionTaskFileBO {
    @NotBlank
    private String fileRole;
    @NotBlank
    private String originalName;
    @NotBlank
    private String storagePath;
    private Long fileSize;
    private String mimeType;
}
