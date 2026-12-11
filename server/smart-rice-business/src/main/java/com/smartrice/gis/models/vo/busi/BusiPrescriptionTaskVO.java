package com.smartrice.gis.models.vo.busi;

import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Data;

import java.math.BigDecimal;
import java.util.Date;
import java.util.List;
import java.util.Map;

@Data
public class BusiPrescriptionTaskVO {
    private Long id;
    private Long farmId;
    private String scopeStatus;
    private Long farmScopeVersion;
    private String farmScopeHash;
    private String taskName;
    private String taskDesc;
    private String status;
    private String algorithmMode;
    private Integer fieldCount;
    private BigDecimal totalArea;
    private String aoiGeojson;
    private String repLocation;
    private Map<String, Object> inputParams;
    private String sceneSearchStatus;
    private Long algorithmRunId;
    private String algorithmTaskId;
    private Integer progress;
    private String progressMessage;
    private String errorMessage;
    private Map<String, Object> resultSummary;
    private Map<String, Object> resultJson;
    /** 科学有效性是结果生命周期元数据；历史产物仍可读，不代表可复用。 */
    private Map<String, Object> scientificValidity;
    private Boolean recomputeRequired;
    private String algorithmSourceCommit;
    /** 仅供服务内部映射状态，禁止向客户端暴露 bucket/objectKey 等存储实现。 */
    @JsonIgnore
    private String zipPackage;
    private String archiveManifest;
    private String cogTransfer;
    private Map<String, Object> artifactManifest;
    /** ZIP 产物包状态：missing|pending|running|ready|failed */
    private String zipPackageStatus;
    private String zipPackageError;
    private Date createTime;
    private Date updateTime;
    /** 是否已登记 RGB 主影像 */
    private Boolean hasInputImage;
    private List<BusiPrescriptionTaskFieldVO> fields;
    private List<BusiPrescriptionTaskFileVO> files;
    private Boolean testOnly;
    private String testRunId;
}
