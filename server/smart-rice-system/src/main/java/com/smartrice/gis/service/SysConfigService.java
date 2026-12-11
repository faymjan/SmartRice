package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.sysConfig.SysConfigBO;
import com.smartrice.gis.models.bo.sysConfig.SysConfigQuery;
import com.smartrice.gis.models.domain.SysConfig;
import com.smartrice.gis.models.vo.SysConfigVO;

import java.util.List;

public interface SysConfigService extends IService<SysConfig>, IBaseService<SysConfig, SysConfigVO> {
    void createConfig(SysConfigBO bo);

    void updateConfig(SysConfigBO bo);

    List<SysConfigVO> listAllWithCondition(SysConfigQuery query);

    PageResult<SysConfigVO> listByPage(SysConfigQuery query);

    /**
     * 更新虚拟仿真接口的全局token
     */
    boolean updateSimulationApiToken();
}
