package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.wmsService.WmsServiceBO;
import com.smartrice.gis.models.bo.wmsService.WmsServiceQuery;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.vo.WmsServiceVO;

import java.util.List;

public interface WmsServiceService extends IService<TbWmsService>, IBaseService<TbWmsService, WmsServiceVO> {
    void createWmsService(WmsServiceBO bo);

    void updateWmsService(WmsServiceBO bo);

    List<WmsServiceVO> listAllWithCondition(WmsServiceQuery query);

    PageResult<WmsServiceVO> listByPage(WmsServiceQuery query);
}
