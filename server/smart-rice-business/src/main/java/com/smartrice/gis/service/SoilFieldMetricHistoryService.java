package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.models.bo.soilFieldMetricHistory.SoilFieldMetricHistoryBO;
import com.smartrice.gis.models.domain.TbSoilFieldMetricHistory;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;

import java.util.List;

public interface SoilFieldMetricHistoryService extends IService<TbSoilFieldMetricHistory> {
    void createHistory(SoilFieldMetricHistoryBO bo);

    void updateHistory(SoilFieldMetricHistoryBO bo);

    List<FieldMetricHistoryPointVO> queryHistoryPoints(Long fieldId, String metricCode, String fromDate, String toDate);
}
