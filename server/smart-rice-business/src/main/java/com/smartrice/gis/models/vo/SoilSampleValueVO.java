package com.smartrice.gis.models.vo;

import lombok.Data;

@Data
public class SoilSampleValueVO {
    private Long sampleId;
    private Double longitude;
    private Double latitude;
    private Double value;
    private String unit;
    private Double distanceM;
    private Boolean insideField;
}
