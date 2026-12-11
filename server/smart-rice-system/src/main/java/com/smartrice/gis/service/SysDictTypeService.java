package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.LabelValue;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeBO;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeQuery;
import com.smartrice.gis.models.domain.SysDictType;
import com.smartrice.gis.models.vo.SysDictTypeVO;

import java.util.List;

public interface SysDictTypeService extends IService<SysDictType>, IBaseService<SysDictType, SysDictTypeVO> {
    void createDictType(SysDictTypeBO bo);

    void updateDictType(SysDictTypeBO bo);

    List<SysDictTypeVO> listAllWithCondition(SysDictTypeQuery query);

    PageResult<SysDictTypeVO> listByPage(SysDictTypeQuery query);

    List<LabelValue<String>> listIdNameWithCondition(SysDictTypeQuery query);
}
