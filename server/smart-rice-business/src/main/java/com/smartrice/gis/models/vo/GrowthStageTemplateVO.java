package com.smartrice.gis.models.vo;

import lombok.Data;

import java.io.Serializable;
import java.util.Date;
import java.util.List;

@Data
public class GrowthStageTemplateVO implements Serializable {
    private Long id;
    private String templateKey;
    private String templateName;
    private String cropType;
    private Integer isDefault;
    private Integer isEnabled;
    private String currentStageCode;
    private List<GrowthStageTemplateItemVO> stages;
    private Date createTime;
    private Date updateTime;
    private String remark;
}
