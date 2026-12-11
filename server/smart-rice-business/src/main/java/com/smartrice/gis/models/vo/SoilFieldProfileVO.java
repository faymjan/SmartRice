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
public class SoilFieldProfileVO implements Serializable {
    private Long id;
    private Long fieldId;
    private String seasonLabel;
    private Integer isCurrent;
    private String publishStatus;
    private String growthStages;
    private String currentGrowthStage;
    private BigDecimal spectralIndex;
    private BigDecimal lna;
    private BigDecimal lai;
    private BigDecimal leafAge;
    private String traitImageUrl;
    private String agronomyDesc;
    private BigDecimal nitrogenKg;
    private BigDecimal medicineL;
    private BigDecimal irrigationMm;
    private String prescriptionSource;
    private Date createTime;
    private Date updateTime;
    private String remark;
}
