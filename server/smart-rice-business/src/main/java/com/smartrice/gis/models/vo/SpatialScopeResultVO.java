package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;

@Data
@AllArgsConstructor
public class SpatialScopeResultVO {
    /** WITHIN, PARTIAL_OVERLAP, OUTSIDE, or UNKNOWN. */
    private String classification;
    private Boolean eligible;
    private Boolean explicitClipRequired;
    private String scopedGeojson;
    private String reason;
}
