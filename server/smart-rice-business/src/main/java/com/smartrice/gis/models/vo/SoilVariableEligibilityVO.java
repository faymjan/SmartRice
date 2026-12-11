package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;

import java.util.List;
import java.util.Map;

@Data
@AllArgsConstructor
public class SoilVariableEligibilityVO {
    private String variable;
    private String unit;
    private String status;
    private Double value;
    private Long sourceTestId;
    private String interpolationMethod;
    private Map<String, Object> methodParams;
    private List<Long> sourceSampleIds;
    private Integer sourceSampleCount;
    private Double nearestDistanceM;
    private Double maxUsedDistanceM;
    private String datasetHash;
    private String failureReason;
}
