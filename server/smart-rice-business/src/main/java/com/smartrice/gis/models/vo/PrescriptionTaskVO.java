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
public class PrescriptionTaskVO implements Serializable {
    private Long id;
    private String taskName;
    private String taskDesc;
    private String status;
    private String statusLabel;
    private String algorithmMode;
    private String algorithmModeLabel;

    private Integer fieldCount;
    private BigDecimal totalArea;
    private String repLocation;

    private String aoiGeojson;
    private Map<String, Object> inputParams;

    private String sceneSearchStatus;
    private List<Map<String, Object>> candidateScenes;
    private String selectedSceneId;

    private String algorithmTaskId;
    private String algorithmReportId;
    private String executionMode;
    private Map<String, Object> resultSummary;
    private Map<String, Object> resultJson;
    private Map<String, Object> artifactManifest;
    private String errorMessage;

    private Integer progress;
    private String progressMessage;

    private Date analyzeStartTime;
    private Date analyzeEndTime;
    private Date createTime;
    private Date updateTime;
    private String remark;

    /** 是否已登记 RGB 主影像（本地路径或对象存储 key） */
    private Boolean hasInputImage;

    /** ZIP 产物包状态：missing|pending|running|ready|failed */
    private String zipPackageStatus;

    /** ZIP 产物包错误信息（failed 时） */
    private String zipPackageError;

    /** 归档状态：none|pending|running|success|partial|failed */
    private String archiveStatus;

    /** 归档失败提示（存在 failed 归档项时） */
    private String archiveError;

    private List<PrescriptionTaskFieldVO> fields;
}
