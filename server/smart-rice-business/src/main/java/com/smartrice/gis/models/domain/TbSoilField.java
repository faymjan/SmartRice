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
@TableName("tb_soil_field")
public class TbSoilField implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("geom")
    private String geom;

    @TableField("code")
    private String code;

    @TableField("name")
    private String name;

    @TableField("create_time")
    private Date createTime;

    @TableField("update_time")
    private Date updateTime;

    @TableField("remark")
    private String remark;

    @TableField("create_by")
    private String createBy;

    @TableField("update_by")
    private String updateBy;

    @TableField("crop_type")
    private String cropType;

    @TableField("area")
    private BigDecimal area;

    @TableField("farm_id")
    private Long farmId;

    @TableField("farm_association_source")
    private String farmAssociationSource;

    @TableField("scope_status")
    private String scopeStatus;

    @TableField("test_only")
    private Boolean testOnly;

    @TableField("test_run_id")
    private String testRunId;
}
