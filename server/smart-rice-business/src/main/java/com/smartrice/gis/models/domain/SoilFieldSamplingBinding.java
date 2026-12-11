package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.util.Date;

@Data
@TableName("soil_field_sampling_binding")
public class SoilFieldSamplingBinding {
    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;
    @TableField("farm_id")
    private Long farmId;
    @TableField("field_id")
    private Long fieldId;
    @TableField("sampling_dataset_id")
    private Long samplingDatasetId;
    private String status;
    @TableField("provenance_type")
    private String provenanceType;
    @TableField("provenance_reference")
    private String provenanceReference;
    @TableField("bound_by")
    private Long boundBy;
    @TableField("bound_at")
    private Date boundAt;
    @TableField("unbound_at")
    private Date unboundAt;
    @TableField("replaced_by_binding_id")
    private Long replacedByBindingId;
}
