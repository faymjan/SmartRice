package com.smartrice.gis.models.vo;

import lombok.Data;

import java.io.Serializable;
import java.util.List;

/**
 * 沙盘【水稻生育期】面板展示数据
 */
@Data
public class ScreenGrowthPhenologyVO implements Serializable {
    private Long templateId;
    private String templateKey;
    private String templateName;
    private String cropType;
    private String currentStageCode;
    private List<GrowthStageTemplateItemVO> stages;
}
