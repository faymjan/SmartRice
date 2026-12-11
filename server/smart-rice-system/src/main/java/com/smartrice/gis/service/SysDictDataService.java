package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataBO;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataQuery;
import com.smartrice.gis.models.domain.SysDictData;
import com.smartrice.gis.models.vo.SysDictDataVO;

import java.util.List;

public interface SysDictDataService extends IService<SysDictData>, IBaseService<SysDictData, SysDictDataVO> {
    void createDictData(SysDictDataBO bo);

    void updateDictData(SysDictDataBO bo);

    List<SysDictDataVO> listAllWithCondition(SysDictDataQuery query);

    List<SysDictDataVO> listByDictType(String dictType);

    PageResult<SysDictDataVO> listByPage(SysDictDataQuery query);
}
