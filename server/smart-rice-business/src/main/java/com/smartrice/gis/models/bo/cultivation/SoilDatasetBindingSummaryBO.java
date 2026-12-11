package com.smartrice.gis.models.bo.cultivation;

import lombok.Data;

import java.util.List;

@Data
public class SoilDatasetBindingSummaryBO {
    private Long farmId;
    private List<Long> fieldIds;
}
