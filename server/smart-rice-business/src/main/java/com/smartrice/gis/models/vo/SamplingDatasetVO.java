package com.smartrice.gis.models.vo;

import lombok.Data;

import java.time.LocalDate;
import java.util.Map;

@Data
public class SamplingDatasetVO {
    private Long datasetId;
    private String datasetName;
    private Long farmId;
    private Long fieldId;
    private Long seasonId;
    private LocalDate samplingDate;
    private Integer sampleCount;
    private String sourceType;
    private String sourceReference;
    private Map<String, Object> provenance;
    private String status;
    private String validationStatus;
    private boolean validForCultivation;
    private String validationReason;
}
