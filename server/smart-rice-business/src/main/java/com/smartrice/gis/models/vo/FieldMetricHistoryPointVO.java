package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class FieldMetricHistoryPointVO implements Serializable {
    private String date;
    private BigDecimal value;
    private String metricCode;
    private String unit;
    private Long profileId;
    private String source;
    private String sourceRefId;
}
