package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;
import java.util.List;
import java.util.Map;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PlantingPlanVO implements Serializable {
    private Long id;
    private String planName;
    private String planDesc;
    private String status;
    private String statusLabel;
    private Long farmId;
    private String scopeStatus;
    private Long farmScopeVersion;

    private Integer fieldCount;
    private BigDecimal totalArea;
    private String primaryCropType;

    private BigDecimal repLongitude;
    private BigDecimal repLatitude;
    private String repLocation;

    private Map<String, Object> inputParams;
    private String algorithmTaskId;
    private String algorithmReportId;
    private String pdfObjectKey;
    private String executionStorageNamespace;
    private Map<String, Object> resultSummary;
    private Map<String, Object> resultJson;
    private String errorMessage;

    private Date analyzeStartTime;
    private Date analyzeEndTime;
    private Date createTime;
    private Date updateTime;
    private String remark;

    private List<PlantingPlanFieldVO> fields;

    /** 分析进度 0-100，仅 running 时有意义 */
    private Integer progress;
    private String progressMessage;
    private Integer totalFields;
    private Integer completedFields;
    private Integer runningFields;
    private Integer failedFields;
    private List<String> activeFieldIds;
    private List<Map<String, Object>> perFieldStatus;
    private Boolean testOnly;
    private String testRunId;
}
