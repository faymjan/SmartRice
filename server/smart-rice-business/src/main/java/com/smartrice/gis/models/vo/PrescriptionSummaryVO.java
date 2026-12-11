package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionSummaryVO implements Serializable {
    private BigDecimal nitrogenKg;
    private BigDecimal medicineL;
    private BigDecimal irrigationMm;
    private String source;
}
