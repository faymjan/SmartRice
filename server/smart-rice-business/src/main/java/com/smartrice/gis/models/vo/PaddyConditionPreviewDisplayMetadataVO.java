package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionPreviewDisplayMetadataVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Integer sourceWidth;
    private Integer sourceHeight;
    private PaddyConditionPreviewCropRectVO safeCropRect;
    private Double displayAspectRatio;
    private Boolean legendEmbedded;
    private String cropSource;
    private Boolean cropVerified;
    private Integer displayWidth;
    private Integer displayHeight;
}
