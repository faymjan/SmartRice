package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionPreviewCropRectVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Integer x;
    private Integer y;
    private Integer width;
    private Integer height;
}
