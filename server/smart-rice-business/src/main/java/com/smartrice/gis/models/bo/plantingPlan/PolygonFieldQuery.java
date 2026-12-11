package com.smartrice.gis.models.bo.plantingPlan;

import jakarta.validation.constraints.NotBlank;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PolygonFieldQuery implements Serializable {
    @NotBlank(message = "geoJson 不能为空")
    private String geoJson;
}
