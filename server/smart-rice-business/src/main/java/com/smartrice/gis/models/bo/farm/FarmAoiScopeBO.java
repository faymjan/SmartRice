package com.smartrice.gis.models.bo.farm;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

@Data
public class FarmAoiScopeBO {
    @NotNull
    private Long farmId;
    @NotBlank
    private String geojson;
    /** Must be explicitly true before a partial overlap may be clipped. */
    private Boolean clipConfirmed;
}
