package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.soilField.SoilFieldBO;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.domain.TbSoilField;
import com.smartrice.gis.models.vo.SoilFieldVO;

import java.util.List;

public interface SoilFieldService extends IService<TbSoilField>, IBaseService<TbSoilField, SoilFieldVO> {
    Long createSoilField(SoilFieldBO bo);

    void updateSoilField(SoilFieldBO bo);

    SoilFieldVO getDetailById(Long id, Boolean withNutrient);

    List<SoilFieldVO> listAllWithCondition(SoilFieldQuery query);

    PageResult<SoilFieldVO> listByPage(SoilFieldQuery query);
}
