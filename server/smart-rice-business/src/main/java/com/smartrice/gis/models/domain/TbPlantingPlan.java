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
@TableName(value = "tb_planting_plan", autoResultMap = true)
public class TbPlantingPlan implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("plan_name")
    private String planName;

    @TableField("plan_desc")
    private String planDesc;

    @TableField("status")
    private String status;

    @TableField("field_count")
    private Integer fieldCount;

    @TableField("total_area")
    private BigDecimal totalArea;

    @TableField("farm_id")
    private Long farmId;

    @TableField("farm_association_source")
    private String farmAssociationSource;

    @TableField("scope_status")
    private String scopeStatus;

    @TableField("farm_scope_version")
    private Long farmScopeVersion;

    @TableField("farm_scope_hash")
    private String farmScopeHash;

    @TableField("service_area_code")
    private String serviceAreaCode;

    @TableField("service_area_version")
    private Long serviceAreaVersion;

    @TableField("service_area_hash")
    private String serviceAreaHash;

    @TableField("soil_eligibility_status")
    private String soilEligibilityStatus;

    @TableField(value = "soil_eligibility_snapshot", typeHandler = JsonbStringTypeHandler.class)
    private String soilEligibilitySnapshot;

    @TableField("owner_user_id")
    private Long ownerUserId;

    @TableField("owner_resolution_status")
    private String ownerResolutionStatus;

    @TableField("primary_crop_type")
    private String primaryCropType;

    @TableField(value = "selection_geom", select = false)
    private String selectionGeom;

    @TableField("rep_longitude")
    private BigDecimal repLongitude;

    @TableField("rep_latitude")
    private BigDecimal repLatitude;

    @TableField("rep_location")
    private String repLocation;

    @TableField(value = "input_params", typeHandler = JsonbStringTypeHandler.class)
    private String inputParams;

    @TableField("algorithm_task_id")
    private String algorithmTaskId;

    @TableField("algorithm_report_id")
    private String algorithmReportId;

    @TableField("pdf_object_key")
    private String pdfObjectKey;

    @TableField("execution_storage_namespace")
    private String executionStorageNamespace;

    @TableField(value = "result_summary", typeHandler = JsonbStringTypeHandler.class)
    private String resultSummary;

    @TableField(value = "result_json", typeHandler = JsonbStringTypeHandler.class)
    private String resultJson;

    @TableField("error_message")
    private String errorMessage;

    @TableField("analyze_start_time")
    private Date analyzeStartTime;

    @TableField("analyze_end_time")
    private Date analyzeEndTime;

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

    @TableField("test_only")
    private Boolean testOnly;

    @TableField("test_run_id")
    private String testRunId;
}
