package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName("tb_soil_nutrient")
public class TbSoilNutrient implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("raw_no")
    private Long rawNo;

    @TableField("admin_code_no")
    private String adminCodeNo;

    @TableField("longitude")
    private BigDecimal longitude;

    @TableField("latitude")
    private BigDecimal latitude;

    @TableField("ph")
    private BigDecimal ph;

    @TableField("organic_matter_g_kg")
    private BigDecimal organicMatterGKg;

    @TableField("alkali_n_mg_kg")
    private BigDecimal alkaliNMgKg;

    @TableField("available_k_mg_kg")
    private BigDecimal availableKMgKg;

    @TableField("available_p_mg_kg")
    private BigDecimal availablePMgKg;

    @TableField("total_n_g_kg")
    private BigDecimal totalNGKg;

    @TableField("total_k_g_kg")
    private BigDecimal totalKGKg;

    @TableField("total_p_g_kg")
    private BigDecimal totalPGKg;

    @TableField("tx")
    private Integer tx;

    @TableField("ty")
    private Integer ty;

    /** Explicit authoritative membership; legacy rows remain null/UNBOUND. */
    @TableField("sampling_dataset_id")
    private Long samplingDatasetId;

    @TableField("field_id")
    private Long fieldId;

    @TableField("binding_status")
    private String bindingStatus;

    @TableField("create_by")
    private Long createBy;

    @TableField("create_time")
    private Date createTime;

    @TableField("update_by")
    private Long updateBy;

    @TableField("update_time")
    private Date updateTime;

    @TableField("remark")
    private String remark;
}
