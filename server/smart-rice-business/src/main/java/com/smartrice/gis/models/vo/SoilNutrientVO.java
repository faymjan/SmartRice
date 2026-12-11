package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilNutrientVO implements Serializable {
    private Long id;
    private Long rawNo;
    private String adminCodeNo;
    private BigDecimal longitude;
    private BigDecimal latitude;
    private BigDecimal ph;
    private BigDecimal organicMatterGKg;
    private BigDecimal alkaliNMgKg;
    private BigDecimal availableKMgKg;
    private BigDecimal availablePMgKg;
    private BigDecimal totalNGKg;
    private BigDecimal totalKGKg;
    private BigDecimal totalPGKg;
    private Integer tx;
    private Integer ty;
    private Long samplingDatasetId;
    private Long fieldId;
    private String bindingStatus;
    private Long createBy;
    private Date createTime;
    private Long updateBy;
    private Date updateTime;
    private String remark;
    private Boolean primarySample;
    private String assignmentType;
    private String assignmentPolicy;
    private Long originalContainingFieldId;
    private Long originalBoundFieldId;
    private Double assignmentDistanceM;
    private String sourceReference;
    private String sourceSha256;
    private Integer sourceRow;
}
