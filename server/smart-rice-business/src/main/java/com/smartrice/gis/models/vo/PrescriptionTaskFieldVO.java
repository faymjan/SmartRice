package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionTaskFieldVO implements Serializable {
    private Long id;
    private Long fieldId;
    private String fieldName;
    private String fieldCode;
    private String cropType;
    private BigDecimal area;
    private Integer sort;
}
