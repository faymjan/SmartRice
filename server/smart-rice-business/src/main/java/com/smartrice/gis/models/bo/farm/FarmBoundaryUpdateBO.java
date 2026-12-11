package com.smartrice.gis.models.bo.farm;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

@Data
public class FarmBoundaryUpdateBO {
    @NotBlank
    private String boundaryGeojson;
    @NotNull
    private Long expectedBoundaryVersion;
    @NotNull
    private Boolean confirmed;
}
