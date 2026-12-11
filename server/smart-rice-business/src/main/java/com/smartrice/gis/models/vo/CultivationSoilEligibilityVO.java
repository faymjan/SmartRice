package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;

import java.util.List;
import java.util.Map;

@Data
@AllArgsConstructor
public class CultivationSoilEligibilityVO {
    private Long fieldId;
    private String status;
    private List<String> measuredVariables;
    private List<String> interpolatedVariables;
    private List<String> missingVariables;
    private List<String> failedInterpolationVariables;
    private Map<String, SoilVariableEligibilityVO> variables;
}
