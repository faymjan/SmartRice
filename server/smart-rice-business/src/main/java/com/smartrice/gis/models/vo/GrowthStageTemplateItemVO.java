package com.smartrice.gis.models.vo;

import lombok.Data;

import java.io.Serializable;

@Data
public class GrowthStageTemplateItemVO implements Serializable {
    private String code;
    private String label;
    private String duration;
    private String stageType;
    private String desc;
    private Integer sortOrder;
}
