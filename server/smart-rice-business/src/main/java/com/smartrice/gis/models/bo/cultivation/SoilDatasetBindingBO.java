package com.smartrice.gis.models.bo.cultivation;

import lombok.Data;

@Data
public class SoilDatasetBindingBO {
    private Long datasetId;
    private String provenanceType;
    private String provenanceReference;
}
