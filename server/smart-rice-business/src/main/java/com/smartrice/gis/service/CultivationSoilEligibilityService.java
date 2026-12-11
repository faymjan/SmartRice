package com.smartrice.gis.service;

import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;

public interface CultivationSoilEligibilityService {
    java.util.List<CultivationSoilEligibilityVO> requireAllReady(TbPlantingPlan plan);
    CultivationSoilEligibilityVO evaluate(Long fieldId, boolean persistProvenance);
    CultivationSoilEligibilityVO evaluate(Long fieldId, Long datasetId, boolean persistProvenance);
    CultivationSoilEligibilityVO requireReady(TbPlantingPlan plan);
    CultivationSoilEligibilityVO requireReady(TbPlantingPlan plan, Long datasetId);
}
