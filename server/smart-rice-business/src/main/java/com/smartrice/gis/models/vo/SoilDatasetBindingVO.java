package com.smartrice.gis.models.vo;

import lombok.Data;

import java.util.Date;

@Data
public class SoilDatasetBindingVO {
    private Long bindingId;
    private Long farmId;
    private Long fieldId;
    private Long datasetId;
    private String datasetName;
    private Integer sampleCount;
    private String sourceType;
    private String sourceReference;
    private String status;
    private String provenanceType;
    private String provenanceReference;
    private Date boundAt;
    private boolean validForCultivation;
    private String validationReason;
}
