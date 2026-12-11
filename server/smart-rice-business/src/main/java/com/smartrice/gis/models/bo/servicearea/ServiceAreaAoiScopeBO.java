package com.smartrice.gis.models.bo.servicearea;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Data
public class ServiceAreaAoiScopeBO {
    @NotBlank
    private String geojson;

    /** Must be explicitly true before a partial overlap may be clipped. */
    private Boolean clipConfirmed;
}
