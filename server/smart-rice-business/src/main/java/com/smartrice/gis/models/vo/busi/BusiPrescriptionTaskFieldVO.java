package com.smartrice.gis.models.vo.busi;

import lombok.Data;

import java.math.BigDecimal;

@Data
public class BusiPrescriptionTaskFieldVO {
    private Long id;
    private Long taskId;
    private Long fieldId;
    private String fieldName;
    private String fieldCode;
    private String cropType;
    private BigDecimal area;
    private Integer sort;
}
