package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;
import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilFieldVO implements Serializable {
    private Long id;
    private String geom;
    private String code;
    private Long displaySequence;
    private String name;
    private Date createTime;
    private Date updateTime;
    private String remark;
    private String createBy;
    private String updateBy;
    private String cropType;
    private BigDecimal area;
    private Long farmId;
    private String scopeStatus;
    /**
     * 田块内采样点养分信息列表（withNutrient=true 时返回）
     */
    private List<SoilNutrientVO> nutrientList;
    private Boolean testOnly;
    private String testRunId;
}
