package com.smartrice.gis.models.bo.busi;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.util.List;
import java.util.Map;

@Data
public class BusiPrescriptionTaskCreateBO {
    private Long farmId;
    @NotBlank
    private String taskName;
    private String taskDesc;
    @NotBlank
    private String algorithmMode;
    private String aoiGeojson;
    private String repLocation;
    private Map<String, Object> inputParams;
    private List<String> fieldIds;
    private Boolean testOnly;
    private String testRunId;
    /** Explicit user consent required before a partial AOI is clipped. */
    private Boolean clipConfirmed;
}
