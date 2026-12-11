package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.util.IdUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SysConfigMapper;
import com.smartrice.gis.models.bo.sysConfig.SysConfigBO;
import com.smartrice.gis.models.bo.sysConfig.SysConfigQuery;
import com.smartrice.gis.models.domain.SysConfig;
import com.smartrice.gis.models.vo.SysConfigVO;
import com.smartrice.gis.service.SysConfigService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Objects;

@Service
public class SysConfigServiceImpl extends ServiceImpl<SysConfigMapper, SysConfig> implements SysConfigService {
    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createConfig(SysConfigBO bo) {
        if (!checkUnique(bo, false)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "config key already exists");
        }
        SysConfig entity = new SysConfig();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        if (!StringUtils.hasText(entity.getConfigType())) {
            entity.setConfigType("N");
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateConfig(SysConfigBO bo) {
        if (!checkUnique(bo, true)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "config key already exists");
        }
        SysConfig entity = new SysConfig();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<SysConfigVO> listAllWithCondition(SysConfigQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public PageResult<SysConfigVO> listByPage(SysConfigQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<SysConfig> page = new Page<>(pageNum, pageSize);
        Page<SysConfig> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }


    //全局key-虚拟仿真接口token
    private static final String SIMULATION_API_TOKEN_KEY = "SYSTEM_SIMULATION_API_TOKEN";

    @Override
    public boolean updateSimulationApiToken() {
        //根据key查询
        LambdaQueryWrapper<SysConfig> lambdaQueryWrapper = new LambdaQueryWrapper<>();
        lambdaQueryWrapper.eq(SysConfig::getConfigKey, SIMULATION_API_TOKEN_KEY);
        //查询操作
        SysConfig tokenConfig = this.getOne(lambdaQueryWrapper);
        //判断是否查询成功
        if (Objects.isNull(tokenConfig)) {
            throw new BusinessException(HttpStatus.NOT_FOUND.getCode(), "config not found");
        }
        //利用hutool的生成新的token
        String uuid = IdUtil.simpleUUID();
        //更新token
        tokenConfig.setConfigValue(uuid);
        return this.updateById(tokenConfig);
    }

    private LambdaQueryWrapper<SysConfig> buildWrapper(SysConfigQuery query) {
        LambdaQueryWrapper<SysConfig> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.like(StringUtils.hasText(query.getConfigName()), SysConfig::getConfigName, query.getConfigName());
        wrapper.like(StringUtils.hasText(query.getConfigKey()), SysConfig::getConfigKey, query.getConfigKey());
        wrapper.eq(StringUtils.hasText(query.getConfigType()), SysConfig::getConfigType, query.getConfigType());
        wrapper.orderByAsc(SysConfig::getConfigId);
        return wrapper;
    }

    private boolean checkUnique(SysConfigBO bo, boolean isUpdate) {
        LambdaQueryWrapper<SysConfig> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysConfig::getConfigKey, bo.getConfigKey());
        if (isUpdate && bo.getConfigId() != null) {
            wrapper.ne(SysConfig::getConfigId, bo.getConfigId());
        }
        return this.count(wrapper) == 0;
    }

    @Override
    public SysConfigVO getVO(SysConfig source) {
        if (source == null) {
            return null;
        }
        SysConfigVO vo = new SysConfigVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<SysConfigVO> getVoList(List<SysConfig> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
