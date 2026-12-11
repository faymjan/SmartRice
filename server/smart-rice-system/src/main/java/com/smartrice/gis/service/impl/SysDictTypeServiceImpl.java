package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SysDictTypeMapper;
import com.smartrice.gis.models.LabelValue;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeBO;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeQuery;
import com.smartrice.gis.models.domain.SysDictType;
import com.smartrice.gis.models.vo.SysDictTypeVO;
import com.smartrice.gis.service.SysDictTypeService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;

@Service
public class SysDictTypeServiceImpl extends ServiceImpl<SysDictTypeMapper, SysDictType> implements SysDictTypeService {
    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createDictType(SysDictTypeBO bo) {
        if (!checkUnique(bo, false)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "dict type already exists");
        }
        SysDictType entity = new SysDictType();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateDictType(SysDictTypeBO bo) {
        if (!checkUnique(bo, true)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "dict type already exists");
        }
        SysDictType entity = new SysDictType();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<SysDictTypeVO> listAllWithCondition(SysDictTypeQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public PageResult<SysDictTypeVO> listByPage(SysDictTypeQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<SysDictType> page = new Page<>(pageNum, pageSize);
        Page<SysDictType> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    @Override
    public List<LabelValue<String>> listIdNameWithCondition(SysDictTypeQuery query) {
        LambdaQueryWrapper<SysDictType> queryWrapper = this.buildWrapper(query);
        //仅查询:dict_name和dict_type
        queryWrapper.select(SysDictType::getDictName, SysDictType::getDictType);
        List<SysDictType> list = this.list(queryWrapper);
        return list.stream().map(record -> new LabelValue<>(record.getDictName(), record.getDictType()))
                .toList();
    }

    private LambdaQueryWrapper<SysDictType> buildWrapper(SysDictTypeQuery query) {
        LambdaQueryWrapper<SysDictType> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.like(StringUtils.hasText(query.getDictName()), SysDictType::getDictName, query.getDictName());
        wrapper.eq(StringUtils.hasText(query.getDictType()), SysDictType::getDictType, query.getDictType());
        wrapper.orderByAsc(SysDictType::getDictId);
        return wrapper;
    }

    private boolean checkUnique(SysDictTypeBO bo, boolean isUpdate) {
        LambdaQueryWrapper<SysDictType> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDictType::getDictType, bo.getDictType());
        if (isUpdate && bo.getDictId() != null) {
            wrapper.ne(SysDictType::getDictId, bo.getDictId());
        }
        return this.count(wrapper) == 0;
    }

    @Override
    public SysDictTypeVO getVO(SysDictType source) {
        if (source == null) {
            return null;
        }
        SysDictTypeVO vo = new SysDictTypeVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<SysDictTypeVO> getVoList(List<SysDictType> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
