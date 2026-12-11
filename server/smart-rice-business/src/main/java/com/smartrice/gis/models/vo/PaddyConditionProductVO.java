package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionProductVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Integer year;
    private String semanticKey;
    private String displayLabel;
    private String unit;
    private String growthStage;
    private String status;
    private Boolean available;
    private String source;
    private String acquisitionStart;
    private String acquisitionEnd;
    private PaddyConditionWmsMetadataVO wms;
    private PaddyConditionLegendMetadataVO legend;
    private PaddyConditionPreviewMetadataVO preview;
}
