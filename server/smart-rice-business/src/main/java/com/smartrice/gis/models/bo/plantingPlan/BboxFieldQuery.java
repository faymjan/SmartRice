package com.smartrice.gis.models.bo.plantingPlan;

import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class BboxFieldQuery implements Serializable {
    @NotNull(message = "minLng 不能为空")
    private BigDecimal minLng;

    @NotNull(message = "minLat 不能为空")
    private BigDecimal minLat;

    @NotNull(message = "maxLng 不能为空")
    private BigDecimal maxLng;

    @NotNull(message = "maxLat 不能为空")
    private BigDecimal maxLat;
}
