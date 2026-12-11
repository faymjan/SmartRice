package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.bean.copier.CopyOptions;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.mapper.SoilFieldMetricHistoryMapper;
import com.smartrice.gis.mapper.SoilFieldProfileMapper;
import com.smartrice.gis.models.bo.soilFieldMetricHistory.SoilFieldMetricHistoryBO;
import com.smartrice.gis.models.domain.TbSoilFieldMetricHistory;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import com.smartrice.gis.service.SoilFieldMetricHistoryService;
import com.smartrice.gis.service.FarmScopeService;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.List;
import java.util.Set;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

@Service
public class SoilFieldMetricHistoryServiceImpl extends ServiceImpl<SoilFieldMetricHistoryMapper, TbSoilFieldMetricHistory>
        implements SoilFieldMetricHistoryService {

    private static final Set<String> ALLOWED_METRICS = Set.of("leaf_age", "lai", "lni", "spectral_index");

    @jakarta.annotation.Resource
    private SoilFieldMapper soilFieldMapper;

    @jakarta.annotation.Resource
    private SoilFieldProfileMapper soilFieldProfileMapper;
    @jakarta.annotation.Resource private FarmScopeService farmScopeService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createHistory(SoilFieldMetricHistoryBO bo) {
        validateMetric(bo.getMetricCode());
        requireReferences(bo.getFieldId(), bo.getProfileId());
        requireUniquePoint(bo.getFieldId(), bo.getMetricCode(), bo.getObsDate(), null);
        TbSoilFieldMetricHistory entity = new TbSoilFieldMetricHistory();
        BeanUtils.copyProperties(bo, entity);
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateHistory(SoilFieldMetricHistoryBO bo) {
        TbSoilFieldMetricHistory entity = this.getById(bo.getId());
        if (entity == null) {
            throw new BusinessException(404, "指标时序记录不存在");
        }
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        if (StringUtils.hasText(bo.getMetricCode())) {
            validateMetric(bo.getMetricCode());
        }
        BeanUtil.copyProperties(bo, entity, CopyOptions.create().setIgnoreNullValue(true));
        requireReferences(entity.getFieldId(), entity.getProfileId());
        requireUniquePoint(entity.getFieldId(), entity.getMetricCode(), entity.getObsDate(), entity.getId());
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<FieldMetricHistoryPointVO> queryHistoryPoints(Long fieldId, String metricCode, String fromDate, String toDate) {
        if (fieldId == null || fieldId <= 0) {
            throw new BusinessException(400, "田块 ID 无效");
        }
        validateMetric(metricCode);
        farmScopeService.requireFarmLinkedField(fieldId);
        validateDateRange(fromDate, toDate);
        return this.baseMapper.selectHistoryPoints(fieldId, metricCode.trim(), fromDate, toDate);
    }

    private void validateMetric(String metricCode) {
        if (!StringUtils.hasText(metricCode) || !ALLOWED_METRICS.contains(metricCode.trim())) {
            throw new BusinessException(400, "指标编码无效，允许：leaf_age/lai/lni/spectral_index");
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

    private void requireUniquePoint(Long fieldId, String metricCode, Date obsDate, Long excludeId) {
        if (fieldId == null || !StringUtils.hasText(metricCode) || obsDate == null) {
            return;
        }
        com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<TbSoilFieldMetricHistory> wrapper =
                new com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<>();
        wrapper.eq(TbSoilFieldMetricHistory::getFieldId, fieldId)
                .eq(TbSoilFieldMetricHistory::getMetricCode, metricCode.trim())
                .eq(TbSoilFieldMetricHistory::getObsDate, obsDate);
        if (excludeId != null) {
            wrapper.ne(TbSoilFieldMetricHistory::getId, excludeId);
        }
        if (this.count(wrapper) > 0) {
            throw new BusinessException(409, "同一田块、指标和日期的记录已存在");
        }
    }

    private void validateDateRange(String fromDate, String toDate) {
        try {
            LocalDate from = StringUtils.hasText(fromDate) ? LocalDate.parse(fromDate.trim()) : null;
            LocalDate to = StringUtils.hasText(toDate) ? LocalDate.parse(toDate.trim()) : null;
            if (from != null && to != null && from.isAfter(to)) {
                throw new BusinessException(400, "开始日期不能晚于结束日期");
            }
        } catch (DateTimeParseException exception) {
            throw new BusinessException(400, "日期格式必须为 YYYY-MM-DD");
        }
    }

    @Override
    public boolean removeById(java.io.Serializable id) {
        TbSoilFieldMetricHistory entity = this.getById(id);
        if (entity == null) throw new BusinessException(404, "指标时序记录不存在");
        farmScopeService.requireFarmLinkedField(entity.getFieldId());
        return super.removeById(id);
    }
}
