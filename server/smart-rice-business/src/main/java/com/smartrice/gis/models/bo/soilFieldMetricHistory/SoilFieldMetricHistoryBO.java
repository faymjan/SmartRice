package com.smartrice.gis.models.bo.soilFieldMetricHistory;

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
public class SoilFieldMetricHistoryBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    @NotNull(message = "田块ID不能为空", groups = CreateGroup.class)
    private Long fieldId;

    private Long profileId;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String seasonLabel;

    @NotNull(message = "指标编码不能为空", groups = CreateGroup.class)
    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String metricCode;

    @NotNull(message = "观测日期不能为空", groups = CreateGroup.class)
    @JsonFormat(pattern = "yyyy-MM-dd", timezone = "Asia/Shanghai")
    private Date obsDate;

    @NotNull(message = "指标值不能为空", groups = CreateGroup.class)
    private BigDecimal metricValue;

    private String remark;
}
