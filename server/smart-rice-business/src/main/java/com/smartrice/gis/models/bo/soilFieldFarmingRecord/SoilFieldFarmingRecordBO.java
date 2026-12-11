package com.smartrice.gis.models.bo.soilFieldFarmingRecord;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.Date;

@Data
public class SoilFieldFarmingRecordBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    @NotNull(message = "田块ID不能为空", groups = CreateGroup.class)
    private Long fieldId;

    private Long profileId;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String seasonLabel;

    @NotNull(message = "农事类型不能为空", groups = CreateGroup.class)
    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String activityType;

    @NotNull(message = "作业日期不能为空", groups = CreateGroup.class)
    @JsonFormat(pattern = "yyyy-MM-dd", timezone = "Asia/Shanghai")
    private Date activityDate;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String activityStatus;

    @Size(max = 128, groups = {CreateGroup.class, UpdateGroup.class})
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
    private String remark;
}
