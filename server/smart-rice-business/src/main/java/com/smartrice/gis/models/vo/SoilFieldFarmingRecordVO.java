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
public class SoilFieldFarmingRecordVO implements Serializable {
    private Long id;
    private Long fieldId;
    private Long profileId;
    private String seasonLabel;
    private String activityType;
    private Date activityDate;
    private String activityStatus;
    private String title;
    private String description;
    private String growthStageCode;
    private BigDecimal nitrogenKg;
    private BigDecimal medicineL;
    private BigDecimal irrigationMm;
    private String materialName;
    private BigDecimal dosage;
    private String dosageUnit;
    private String executor;
    private String source;
    private String sourceRefId;
    private String attachmentUrls;
    private Date createTime;
    private Date updateTime;
    private String remark;
}
