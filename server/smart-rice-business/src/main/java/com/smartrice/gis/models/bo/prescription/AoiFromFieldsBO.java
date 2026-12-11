package com.smartrice.gis.models.bo.prescription;

import jakarta.validation.constraints.NotEmpty;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AoiFromFieldsBO implements Serializable {
    @NotEmpty(message = "请至少选择一个田块")
    private List<Long> fieldIds;
}
