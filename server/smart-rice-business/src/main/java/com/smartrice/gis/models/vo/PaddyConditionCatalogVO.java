package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionCatalogVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Integer year;
    private Integer expectedProductCount;
    private List<PaddyConditionProductVO> products;
}
