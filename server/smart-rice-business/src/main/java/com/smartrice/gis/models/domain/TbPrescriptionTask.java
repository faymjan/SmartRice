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
@TableName(value = "busi_prescription_task", autoResultMap = true)
public class TbPrescriptionTask implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("task_name")
    private String taskName;

    @TableField("task_desc")
    private String taskDesc;

    @TableField("status")
    private String status;

    @TableField("algorithm_mode")
    private String algorithmMode;

    @TableField("field_count")
    private Integer fieldCount;

    @TableField("total_area")
    private BigDecimal totalArea;

    @TableField(value = "aoi_geom", select = false)
    private String aoiGeom;

    @TableField(value = "aoi_geojson", typeHandler = JsonbStringTypeHandler.class)
    private String aoiGeojson;

    @TableField("rep_location")
    private String repLocation;

    @TableField(value = "input_params", typeHandler = JsonbStringTypeHandler.class)
    private String inputParams;

    @TableField("scene_search_status")
    private String sceneSearchStatus;

    @TableField(value = "candidate_scenes", typeHandler = JsonbStringTypeHandler.class)
    private String candidateScenes;

    @TableField("selected_scene_id")
    private String selectedSceneId;

    @TableField("algorithm_task_id")
    private String algorithmTaskId;

    @TableField("algorithm_report_id")
    private String algorithmReportId;

    @TableField("execution_mode")
    private String executionMode;

    @TableField(value = "result_summary", typeHandler = JsonbStringTypeHandler.class)
    private String resultSummary;

    @TableField(value = "result_json", typeHandler = JsonbStringTypeHandler.class)
    private String resultJson;

    @TableField(value = "artifact_manifest", typeHandler = JsonbStringTypeHandler.class)
    private String artifactManifest;

    @TableField("error_message")
    private String errorMessage;

    @TableField("progress")
    private Integer progress;

    @TableField("progress_message")
    private String progressMessage;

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
}
