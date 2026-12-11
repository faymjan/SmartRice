package com.smartrice.gis.models.bo.farm;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.util.List;

@Data
public class UserFarmAuthorizationBO {
    @NotNull
    private Long userId;
    @NotEmpty
    private List<Long> farmIds;
    @NotNull
    private Boolean confirmed;
}
