package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PolygonFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanBO;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanQuery;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.vo.PlantingPlanVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;

import java.util.List;

public interface PlantingPlanService extends IService<TbPlantingPlan>, IBaseService<TbPlantingPlan, PlantingPlanVO> {

    Long createPlantingPlan(PlantingPlanBO bo);

    void updatePlantingPlan(PlantingPlanBO bo);

    void deletePlantingPlan(Long id);

    PlantingPlanVO getDetailById(Long id);

    PageResult<PlantingPlanVO> listByPage(PlantingPlanQuery query);

    List<ScreenSoilFieldVO> queryFieldsByBbox(BboxFieldQuery query);

    List<ScreenSoilFieldVO> queryFieldsByPolygon(PolygonFieldQuery query);
}
