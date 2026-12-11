package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.bean.copier.CopyOptions;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldFarmingRecordMapper;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.mapper.SoilFieldProfileMapper;
import com.smartrice.gis.models.bo.soilFieldFarmingRecord.SoilFieldFarmingRecordBO;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.domain.TbSoilFieldFarmingRecord;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;
import com.smartrice.gis.service.SoilFieldFarmingRecordService;
import com.smartrice.gis.service.FarmScopeService;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;

@Service
public class SoilFieldFarmingRecordServiceImpl extends ServiceImpl<SoilFieldFarmingRecordMapper, TbSoilFieldFarmingRecord>
        implements SoilFieldFarmingRecordService {

    @jakarta.annotation.Resource
    private SoilFieldMapper soilFieldMapper;

    @jakarta.annotation.Resource
    private SoilFieldProfileMapper soilFieldProfileMapper;
    @jakarta.annotation.Resource private FarmScopeService farmScopeService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createRecord(SoilFieldFarmingRecordBO bo) {
        requireReferences(bo.getFieldId(), bo.getProfileId());
        TbSoilFieldFarmingRecord entity = new TbSoilFieldFarmingRecord();
        BeanUtils.copyProperties(bo, entity);
        applyDefaults(entity);
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateRecord(SoilFieldFarmingRecordBO bo) {
        TbSoilFieldFarmingRecord entity = this.getById(bo.getId());
        if (entity == null) {
            throw new BusinessException(404, "农事记录不存在");
        }
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        BeanUtil.copyProperties(bo, entity, CopyOptions.create().setIgnoreNullValue(true));
        requireReferences(entity.getFieldId(), entity.getProfileId());
        applyDefaults(entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public SoilFieldFarmingRecordVO getVoById(Long id) {
        TbSoilFieldFarmingRecord entity = this.getById(id);
        if (entity != null) farmScopeService.requireFarmLinkedField(entity.getFieldId());
        return entity == null ? null : toVo(entity);
    }

    @Override
    public List<SoilFieldFarmingRecordVO> listByFieldId(Long fieldId) {
        if (fieldId == null || fieldId <= 0) {
            throw new BusinessException(400, "田块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(fieldId);
        LambdaQueryWrapper<TbSoilFieldFarmingRecord> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(TbSoilFieldFarmingRecord::getFieldId, fieldId)
                .orderByDesc(TbSoilFieldFarmingRecord::getActivityDate)
                .orderByDesc(TbSoilFieldFarmingRecord::getId);
        return this.list(wrapper).stream().map(this::toVo).collect(Collectors.toList());
    }

    private void applyDefaults(TbSoilFieldFarmingRecord entity) {
        if (!StringUtils.hasText(entity.getActivityStatus())) {
            entity.setActivityStatus("completed");
        }
        if (!StringUtils.hasText(entity.getSource())) {
            entity.setSource("manual");
        }
        if (!StringUtils.hasText(entity.getAttachmentUrls())) {
            entity.setAttachmentUrls("[]");
        }
    }

    private void requireReferences(Long fieldId, Long profileId) {
        if (fieldId == null || fieldId <= 0) {
            throw new BusinessException(400, "田块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(fieldId);
        if (profileId == null) {
            return;
        }
        TbSoilFieldProfile profile = soilFieldProfileMapper.selectById(profileId);
        if (profile == null) {
            throw new BusinessException(404, "展示档案不存在");
        }
        if (!fieldId.equals(profile.getFieldId())) {
            throw new BusinessException(400, "展示档案不属于指定田块");
        }
    }

    private SoilFieldFarmingRecordVO toVo(TbSoilFieldFarmingRecord entity) {
        SoilFieldFarmingRecordVO vo = new SoilFieldFarmingRecordVO();
        BeanUtils.copyProperties(entity, vo);
        return vo;
    }

    @Override
    public boolean removeById(java.io.Serializable id) {
        TbSoilFieldFarmingRecord entity = this.getById(id);
        if (entity == null) throw new BusinessException(404, "农事记录不存在");
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        return super.removeById(id);
    }
}
