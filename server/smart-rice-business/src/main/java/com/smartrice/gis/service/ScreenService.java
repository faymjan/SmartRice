package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import com.smartrice.gis.models.vo.FieldStatisticVO;
import com.smartrice.gis.models.vo.ScreenFieldDetailVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;

import java.util.List;

/**
 * 大屏服务
 */
public interface ScreenService {

    /**
     * 田块信息统计
     * @return 田块信息统计
     */
    FieldStatisticVO queryFieldStatisticData();

    /**
     * 田块列表
     * @param query 查询参数
     * @return 田块列表
     */
    List<ScreenSoilFieldVO> queryFieldList(SoilFieldQuery query);

    /**
     * 田块公开详情（移动扫码页 / 弹窗二维码）
     */
    ScreenFieldDetailVO queryFieldDetail(Long id, Boolean withNutrient, Boolean withGeom);

    /**
     * 田块指标历史（移动详情历史分析）
     */
    List<FieldMetricHistoryPointVO> queryFieldMetricHistory(Long id, String metric, String from, String to);

    /**
     * 田块农事记录（登录后的移动详情只读视图）。
     */
    List<SoilFieldFarmingRecordVO> queryFieldOperations(Long id);
}
