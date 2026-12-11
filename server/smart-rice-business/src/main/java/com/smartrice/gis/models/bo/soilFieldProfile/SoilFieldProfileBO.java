package com.smartrice.gis.models.bo.soilFieldProfile;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
public class SoilFieldProfileBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    @NotNull(message = "田块ID不能为空", groups = CreateGroup.class)
    private Long fieldId;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String seasonLabel;

    private Integer isCurrent;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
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
    private String remark;
}
