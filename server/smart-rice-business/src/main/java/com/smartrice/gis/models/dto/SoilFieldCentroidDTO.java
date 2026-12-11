package com.smartrice.gis.models.dto;

import lombok.Data;

import java.math.BigDecimal;

@Data
public class SoilFieldCentroidDTO {
    private Long id;
    private String name;
    private String code;
    private String cropType;
    private BigDecimal area;
    private BigDecimal centerLng;
    private BigDecimal centerLat;
}
