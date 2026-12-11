package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.vo.SamplingDatasetVO;

import java.util.List;

public interface SamplingDatasetService {
    SamplingDataset createAndFinalize(Long fieldId, List<SoilNutrientBO> points);
    void finalizeActive(SamplingDataset dataset);
    List<SamplingDataset> listAvailable(Long fieldId);
    SamplingDataset requireActiveForField(Long datasetId, Long fieldId);
    SamplingDatasetVO detail(Long datasetId);
    List<SamplingDatasetVO> listAvailableForFarm(Long farmId);
    SamplingDatasetVO toVo(SamplingDataset dataset);
}
