package com.smartrice.gis.models.bo.soilNutrient;

import com.smartrice.gis.common.request.BasePageQuery;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@EqualsAndHashCode(callSuper = true)
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilNutrientQuery extends BasePageQuery implements Serializable {
    private Long rawNo;
    private String adminCodeNo;
    private BigDecimal minPh;
    private BigDecimal maxPh;
}
