package com.smartrice.gis.models.vo;

import lombok.Data;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

@Data
public class CultivationBatchPreflightVO {
    private boolean batchSubmitAllowed;
    private int selectedFieldCount;
    private int readyFieldCount;
    private List<FieldReadiness> fields = new ArrayList<>();

    @Data
    public static class FieldReadiness {
        private Long fieldId;
        private Long samplingDatasetId;
        private String status;
        private String blockedReason;
        private LocalDate samplingDate;
        private Integer pointCount;
        private String validationStatus;
        private String sourceSummary;
        private SoilNutrientVO primarySample;
        private CultivationSoilEligibilityVO soilExecutionReadiness;
    }
}
