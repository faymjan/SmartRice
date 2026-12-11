package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.bean.copier.CopyOptions;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.mapper.SoilFieldProfileMapper;
import com.smartrice.gis.models.bo.soilFieldProfile.SoilFieldProfileBO;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.vo.SoilFieldProfileVO;
import com.smartrice.gis.service.SoilFieldProfileService;
import com.smartrice.gis.service.FarmScopeService;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;

@Service
public class SoilFieldProfileServiceImpl extends ServiceImpl<SoilFieldProfileMapper, TbSoilFieldProfile>
        implements SoilFieldProfileService {

    @jakarta.annotation.Resource
    private SoilFieldMapper soilFieldMapper;
    @jakarta.annotation.Resource private FarmScopeService farmScopeService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createProfile(SoilFieldProfileBO bo) {
        requireField(bo.getFieldId());
        TbSoilFieldProfile entity = new TbSoilFieldProfile();
        BeanUtils.copyProperties(bo, entity);
        applyDefaults(entity);
        if (entity.getIsCurrent() != null && entity.getIsCurrent() == 1) {
            clearOtherCurrent(entity.getFieldId(), null);
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateProfile(SoilFieldProfileBO bo) {
        TbSoilFieldProfile entity = this.getById(bo.getId());
        if (entity == null) {
            throw new BusinessException(404, "展示档案不存在");
        }
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        BeanUtil.copyProperties(bo, entity, CopyOptions.create().setIgnoreNullValue(true));
        requireField(entity.getFieldId());
        applyDefaults(entity);
        if (entity.getIsCurrent() != null && entity.getIsCurrent() == 1) {
            clearOtherCurrent(entity.getFieldId(), entity.getId());
        }
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public SoilFieldProfileVO getVoById(Long id) {
        TbSoilFieldProfile entity = this.getById(id);
        if (entity != null) farmScopeService.requireFarmLinkedField(entity.getFieldId());
        return entity == null ? null : toVo(entity);
    }

    @Override
    public List<SoilFieldProfileVO> listByFieldId(Long fieldId) {
        requireField(fieldId);
        LambdaQueryWrapper<TbSoilFieldProfile> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(TbSoilFieldProfile::getFieldId, fieldId)
                .orderByDesc(TbSoilFieldProfile::getIsCurrent)
                .orderByDesc(TbSoilFieldProfile::getUpdateTime);
        return this.list(wrapper).stream().map(this::toVo).collect(Collectors.toList());
    }

    private void applyDefaults(TbSoilFieldProfile entity) {
        if (!StringUtils.hasText(entity.getSeasonLabel())) {
            entity.setSeasonLabel("");
        }
        if (entity.getIsCurrent() == null) {
            entity.setIsCurrent(0);
        }
        if (!StringUtils.hasText(entity.getPublishStatus())) {
            entity.setPublishStatus("draft");
        }
        if (!StringUtils.hasText(entity.getGrowthStages())) {
            entity.setGrowthStages("[]");
        }
        if (!StringUtils.hasText(entity.getPrescriptionSource())) {
            entity.setPrescriptionSource("manual");
        }
    }

    private void clearOtherCurrent(Long fieldId, Long excludeId) {
        LambdaUpdateWrapper<TbSoilFieldProfile> wrapper = new LambdaUpdateWrapper<>();
        wrapper.eq(TbSoilFieldProfile::getFieldId, fieldId)
                .eq(TbSoilFieldProfile::getIsCurrent, 1)
                .set(TbSoilFieldProfile::getIsCurrent, 0);
        if (excludeId != null) {
            wrapper.ne(TbSoilFieldProfile::getId, excludeId);
        }
        this.update(wrapper);
    }

    private void requireField(Long fieldId) {
        if (fieldId == null || fieldId <= 0) {
            throw new BusinessException(400, "田块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(fieldId);
    }

    @Override
    public boolean removeById(java.io.Serializable id) {
        TbSoilFieldProfile entity = this.getById(id);
        if (entity == null) throw new BusinessException(404, "展示档案不存在");
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        return super.removeById(id);
    }

    private SoilFieldProfileVO toVo(TbSoilFieldProfile entity) {
        SoilFieldProfileVO vo = new SoilFieldProfileVO();
        BeanUtils.copyProperties(entity, vo);
        return vo;
    }
}
