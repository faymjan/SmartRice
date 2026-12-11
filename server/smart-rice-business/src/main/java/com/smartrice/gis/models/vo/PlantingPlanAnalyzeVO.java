package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PlantingPlanAnalyzeVO implements Serializable {
    private Long planId;
    private String taskId;
    private String status;
}
