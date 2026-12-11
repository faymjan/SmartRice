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
@TableName(value = "tb_soil_field_farming_record", autoResultMap = true)
public class TbSoilFieldFarmingRecord implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("field_id")
    private Long fieldId;

    @TableField("profile_id")
    private Long profileId;

    @TableField("season_label")
    private String seasonLabel;

    @TableField("activity_type")
    private String activityType;

    @TableField("activity_date")
    private Date activityDate;

    @TableField("activity_status")
    private String activityStatus;

    @TableField("title")
    private String title;

    @TableField("description")
    private String description;

    @TableField("growth_stage_code")
    private String growthStageCode;

    @TableField("nitrogen_kg")
    private BigDecimal nitrogenKg;

    @TableField("medicine_l")
    private BigDecimal medicineL;

    @TableField("irrigation_mm")
    private BigDecimal irrigationMm;

    @TableField("material_name")
    private String materialName;

    @TableField("dosage")
    private BigDecimal dosage;

    @TableField("dosage_unit")
    private String dosageUnit;

    @TableField("executor")
    private String executor;

    @TableField("source")
    private String source;

    @TableField("source_ref_id")
    private String sourceRefId;

    @TableField(value = "attachment_urls", typeHandler = JsonbStringTypeHandler.class)
    private String attachmentUrls;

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
