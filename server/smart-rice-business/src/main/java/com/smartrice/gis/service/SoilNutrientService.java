package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientQuery;
import com.smartrice.gis.models.domain.TbSoilNutrient;
import com.smartrice.gis.models.vo.SoilNutrientVO;

import java.util.List;

public interface SoilNutrientService extends IService<TbSoilNutrient>, IBaseService<TbSoilNutrient, SoilNutrientVO> {
    void createSoilNutrient(SoilNutrientBO bo);

    /** A single manual-entry group or import file becomes exactly one dataset. */
    Long createSamplingDataset(Long fieldId, List<SoilNutrientBO> points);

    void updateSoilNutrient(SoilNutrientBO bo);

    List<SoilNutrientVO> listAllWithCondition(SoilNutrientQuery query);

    PageResult<SoilNutrientVO> listByPage(SoilNutrientQuery query);
}
