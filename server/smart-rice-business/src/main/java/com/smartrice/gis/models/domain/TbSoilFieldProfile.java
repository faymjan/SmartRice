package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.smartrice.gis.mybatis.handler.JsonbStringTypeHandler;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName(value = "tb_soil_field_profile", autoResultMap = true)
public class TbSoilFieldProfile implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("field_id")
    private Long fieldId;

    @TableField("season_label")
    private String seasonLabel;

    @TableField("is_current")
    private Integer isCurrent;

    @TableField("publish_status")
    private String publishStatus;

    @TableField(value = "growth_stages", typeHandler = JsonbStringTypeHandler.class)
    private String growthStages;

    @TableField("current_growth_stage")
    private String currentGrowthStage;

    @TableField("spectral_index")
    private BigDecimal spectralIndex;

    @TableField("lna")
    private BigDecimal lna;

    @TableField("lai")
    private BigDecimal lai;

    @TableField("leaf_age")
    private BigDecimal leafAge;

    @TableField("trait_image_url")
    private String traitImageUrl;

    @TableField("agronomy_desc")
    private String agronomyDesc;

    @TableField("nitrogen_kg")
    private BigDecimal nitrogenKg;

    @TableField("medicine_l")
    private BigDecimal medicineL;

    @TableField("irrigation_mm")
    private BigDecimal irrigationMm;

    @TableField("prescription_source")
    private String prescriptionSource;

    @TableField("create_time")
    private Date createTime;

    @TableField("update_time")
    private Date updateTime;

    @TableField("create_by")
    private String createBy;

    @TableField("update_by")
    private String updateBy;

    @TableField("remark")
    private String remark;
}
