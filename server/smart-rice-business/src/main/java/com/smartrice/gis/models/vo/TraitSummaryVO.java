package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class TraitSummaryVO implements Serializable {
    private BigDecimal spectralIndex;
    private BigDecimal lna;
    private BigDecimal lai;
    private BigDecimal leafAge;
    private String imageUrl;
}
