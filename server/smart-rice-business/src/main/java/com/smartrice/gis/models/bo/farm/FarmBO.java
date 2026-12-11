package com.smartrice.gis.models.bo.farm;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Data
public class FarmBO {
    private Long id;
    @NotBlank
    private String farmCode;
    @NotBlank
    private String farmName;
    /** Authoritative Polygon/MultiPolygon GeoJSON in EPSG:4326. */
    private String boundaryGeojson;
    private String status;
    private String remark;
}
