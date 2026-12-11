package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.mapper.WmsServiceMapper;
import com.smartrice.gis.models.bo.wmsService.WmsServiceBO;
import com.smartrice.gis.models.bo.wmsService.WmsServiceQuery;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.vo.WmsServiceVO;
import com.smartrice.gis.service.WmsServiceService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;

@Service
public class WmsServiceServiceImpl extends ServiceImpl<WmsServiceMapper, TbWmsService> implements WmsServiceService {
    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createWmsService(WmsServiceBO bo) {
        TbWmsService entity = new TbWmsService();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        if (entity.getParentId() == null) {
            entity.setParentId(0L);
        }
        if (entity.getStatus() == null) {
            entity.setStatus(1);
        }
        if (entity.getSort() == null) {
            entity.setSort(0);
        }
        if (entity.getGeoserverWmsMaxZoom() == null) {
            entity.setGeoserverWmsMaxZoom(18);
        }
        if (entity.getGeoserverWmsMinZoom() == null) {
            entity.setGeoserverWmsMinZoom(0);
        }
        if (!StringUtils.hasText(entity.getServiceParams())) {
            entity.setServiceParams("{}");
        }
        if (!StringUtils.hasText(entity.getOtherParams())) {
            entity.setOtherParams("{}");
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateWmsService(WmsServiceBO bo) {
        TbWmsService entity = new TbWmsService();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<WmsServiceVO> listAllWithCondition(WmsServiceQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public PageResult<WmsServiceVO> listByPage(WmsServiceQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<TbWmsService> page = new Page<>(pageNum, pageSize);
        Page<TbWmsService> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    private LambdaQueryWrapper<TbWmsService> buildWrapper(WmsServiceQuery query) {
        LambdaQueryWrapper<TbWmsService> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.eq(query.getParentId() != null, TbWmsService::getParentId, query.getParentId());
        wrapper.eq(query.getNodeType() != null, TbWmsService::getNodeType, query.getNodeType());
        wrapper.eq(query.getStatus() != null, TbWmsService::getStatus, query.getStatus());
        wrapper.like(StringUtils.hasText(query.getName()), TbWmsService::getName, query.getName());
        wrapper.orderByAsc(TbWmsService::getSort).orderByAsc(TbWmsService::getId);
        return wrapper;
    }

    @Override
    public WmsServiceVO getVO(TbWmsService source) {
        if (source == null) {
            return null;
        }
        WmsServiceVO vo = new WmsServiceVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<WmsServiceVO> getVoList(List<TbWmsService> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
