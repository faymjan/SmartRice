package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDate;
import java.util.Date;

/** An authoritative, single-field sampling batch. */
@Data
@TableName("sampling_datasets")
public class SamplingDataset {
    @TableId(value = "id", type = IdType.ASSIGN_ID) private Long id;
    @TableField("farm_id") private Long farmId;
    @TableField("field_id") private Long fieldId;
    @TableField("dataset_name") private String datasetName;
    @TableField("season_id") private Long seasonId;
    @TableField("sampling_date") private LocalDate samplingDate;
    @TableField("source_type") private String sourceType;
    @TableField("source_reference") private String sourceReference;
    private String provenance;
    @TableField("dataset_checksum") private String datasetChecksum;
    @TableField("point_count") private Integer pointCount;
    @TableField("status") private String status;
    @TableField("validation_status") private String validationStatus;
    @TableField("created_at") private Date createdAt;
    @TableField("updated_at") private Date updatedAt;
    @TableField("created_by") private Long createdBy;
}
