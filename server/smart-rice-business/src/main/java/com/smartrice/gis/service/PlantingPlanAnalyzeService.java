package com.smartrice.gis.service;

import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.models.vo.PlantingPlanAnalyzeVO;
import com.smartrice.gis.models.vo.PlantingPlanVO;

import java.util.Map;

public interface PlantingPlanAnalyzeService {

    PlantingPlanAnalyzeVO submitAnalyze(Long planId);

    PlantingPlanVO syncProgress(Long planId);

    /** Internal scheduler entry point; never exposed as an unauthenticated HTTP operation. */
    PlantingPlanVO syncProgressInternal(Long planId);

    PresignedUrlResult getPdfPresignedUrl(Long planId);

    byte[] downloadPdf(Long planId);

    Map<String, Object> downloadJson(Long planId);
}
