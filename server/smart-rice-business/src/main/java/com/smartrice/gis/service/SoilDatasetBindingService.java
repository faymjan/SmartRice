package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.cultivation.SoilDatasetBindingBO;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;

import java.util.List;

public interface SoilDatasetBindingService {
    SoilDatasetBindingVO current(Long fieldId);
    SoilDatasetBindingVO requireCurrent(Long fieldId);
    SoilDatasetBindingVO bind(Long fieldId, SoilDatasetBindingBO request);
    void unbind(Long fieldId);
    List<SoilDatasetBindingVO> summary(Long farmId, List<Long> fieldIds);
}
