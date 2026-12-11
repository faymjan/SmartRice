package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionWmsMetadataVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private String workspace;
    private String layerName;
    private String styleName;
    private String crs;
    private String bbox;
    private String checksumSha256;
}
