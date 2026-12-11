package com.smartrice.gis.models.bo.soilField;

import com.smartrice.gis.common.request.BasePageQuery;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;

@EqualsAndHashCode(callSuper = true)
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilFieldQuery extends BasePageQuery {
    private String code;
    private Long displaySequence;
    private String name;
    private String cropType;
    private BigDecimal minArea;
    private BigDecimal maxArea;
    private Boolean includeTestOnly;
    private Long farmId;
}
