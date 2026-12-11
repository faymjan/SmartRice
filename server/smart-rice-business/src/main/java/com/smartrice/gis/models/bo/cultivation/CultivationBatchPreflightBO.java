package com.smartrice.gis.models.bo.cultivation;

import lombok.Data;
import java.util.List;

@Data
public class CultivationBatchPreflightBO {
    private Long farmId;
    private Long seasonId;
    private List<FieldSelection> fields;

    @Data
    public static class FieldSelection {
        private Long fieldId;
        /** Optional only when exactly one valid dataset exists for the field. */
        private Long samplingDatasetId;
    }
}
