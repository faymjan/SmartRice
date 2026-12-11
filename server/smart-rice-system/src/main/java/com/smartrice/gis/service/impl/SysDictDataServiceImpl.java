package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.mapper.SysDictDataMapper;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataBO;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataQuery;
import com.smartrice.gis.models.domain.SysDictData;
import com.smartrice.gis.models.vo.SysDictDataVO;
import com.smartrice.gis.service.SysDictDataService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;

@Service
public class SysDictDataServiceImpl extends ServiceImpl<SysDictDataMapper, SysDictData> implements SysDictDataService {
    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createDictData(SysDictDataBO bo) {
        SysDictData entity = new SysDictData();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        if (entity.getDictSort() == null) {
            entity.setDictSort(0);
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateDictData(SysDictDataBO bo) {
        SysDictData entity = new SysDictData();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<SysDictDataVO> listAllWithCondition(SysDictDataQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public List<SysDictDataVO> listByDictType(String dictType) {
        LambdaQueryWrapper<SysDictData> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(StringUtils.hasText(dictType), SysDictData::getDictType, dictType);
        wrapper.orderByAsc(SysDictData::getDictSort);
        return getVoList(this.list(wrapper));
    }

    @Override
    public PageResult<SysDictDataVO> listByPage(SysDictDataQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<SysDictData> page = new Page<>(pageNum, pageSize);
        Page<SysDictData> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    private LambdaQueryWrapper<SysDictData> buildWrapper(SysDictDataQuery query) {
        LambdaQueryWrapper<SysDictData> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.eq(StringUtils.hasText(query.getDictType()), SysDictData::getDictType, query.getDictType());
        wrapper.like(StringUtils.hasText(query.getDictLabel()), SysDictData::getDictLabel, query.getDictLabel());
        wrapper.eq(StringUtils.hasText(query.getStatus()), SysDictData::getStatus, query.getStatus());
        wrapper.orderByAsc(SysDictData::getDictSort);
        return wrapper;
    }

    @Override
    public SysDictDataVO getVO(SysDictData source) {
        if (source == null) {
            return null;
        }
        SysDictDataVO vo = new SysDictDataVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<SysDictDataVO> getVoList(List<SysDictData> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
