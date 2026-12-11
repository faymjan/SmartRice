package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.List;

/**
 * 大屏/移动端田块公开详情（扫码页）
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class ScreenFieldDetailVO implements Serializable {
    private Long id;
    private String code;
    private Long displaySequence;
    private String name;
    private String cropType;
    private String cropTypeLabel;
    private BigDecimal area;
    /** 面积（亩），两位小数字符串 */
    private String areaMu;
    private Double repLongitude;
    private Double repLatitude;
    /** 扫码跳转 canonical URL */
    private String detailPageUrl;
    /** withGeom=true 时返回 */
    private String geom;
    private List<SoilNutrientVO> nutrientList;

    /** 生长阶段条（来自 tb_soil_field_profile） */
    private List<GrowthStageItemVO> growthStages;
    /** 当前高亮阶段下标（0-based） */
    private Integer currentGrowthStageIndex;
    private TraitSummaryVO traitSummary;
    private AgronomySummaryVO agronomySummary;
    private PrescriptionSummaryVO prescriptionSummary;
}
