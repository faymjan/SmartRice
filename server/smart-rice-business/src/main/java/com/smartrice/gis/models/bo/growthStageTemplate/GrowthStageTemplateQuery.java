package com.smartrice.gis.models.bo.growthStageTemplate;

import lombok.Data;

import java.io.Serializable;

@Data
public class GrowthStageTemplateQuery implements Serializable {
    private String templateKey;
    private String templateName;
    private String cropType;
    private Integer isEnabled;
}
