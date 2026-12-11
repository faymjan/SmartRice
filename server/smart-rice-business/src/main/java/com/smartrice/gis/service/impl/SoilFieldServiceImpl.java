package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.bean.copier.CopyOptions;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldFarmingRecordMapper;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.mapper.SoilFieldMetricHistoryMapper;
import com.smartrice.gis.mapper.SoilFieldProfileMapper;
import com.smartrice.gis.models.bo.soilField.SoilFieldBO;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.domain.TbSoilField;
import com.smartrice.gis.models.domain.TbSoilFieldFarmingRecord;
import com.smartrice.gis.models.domain.TbSoilFieldMetricHistory;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.vo.SoilFieldVO;
import com.smartrice.gis.service.SoilFieldService;
import com.smartrice.gis.service.SoilNutrientService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import jakarta.annotation.Resource;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.io.Serializable;
import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Optional;

@Service
public class SoilFieldServiceImpl extends ServiceImpl<SoilFieldMapper, TbSoilField> implements SoilFieldService {

    @Resource
    private SoilNutrientService soilNutrientService;

    @Resource
    private SoilFieldProfileMapper soilFieldProfileMapper;

    @Resource
    private SoilFieldFarmingRecordMapper soilFieldFarmingRecordMapper;

    @Resource
    private SoilFieldMetricHistoryMapper soilFieldMetricHistoryMapper;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private SpatialServiceAreaService spatialServiceAreaService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    @CacheEvict(cacheNames = "screen:field-list", allEntries = true)
    public Long createSoilField(SoilFieldBO bo) {
        Long farmId = farmScopeService.requireActiveFarm(bo.getFarmId());
        if (!StringUtils.hasText(bo.getGeom())) {
            throw new BusinessException(422, "field geometry is required inside the Shanghai service area");
        }
        String scopedGeom = spatialServiceAreaService.requireWithinOrExplicitClip(bo.getGeom(), false);
        TbSoilField entity = buildFieldEntityFromBo(bo);
        entity.setFarmId(farmId);
        entity.setScopeStatus("VALID");
        if (entity.getId() == null) {
            entity.setId(IdWorker.getId());
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        entity.setTestOnly(Boolean.TRUE.equals(bo.getTestOnly()));
        entity.setTestRunId(normalizeTestRunId(bo.getTestRunId(), entity.getTestOnly()));
        this.baseMapper.insertWithoutGeom(entity);

        applyGeomChange(entity.getId(), scopedGeom);

        createNutrientListIfPresent(entity.getId(), bo.getNutrientList());
        return entity.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    @CacheEvict(cacheNames = "screen:field-list", allEntries = true)
    public void updateSoilField(SoilFieldBO bo) {
        TbSoilField entity = this.getById(bo.getId());
        if (entity == null) {
            throw new BusinessException(404, "soil field not found");
        }
        farmScopeService.requireFieldAccess(entity.getFarmId(), entity.getId());
        if (bo.getFarmId() != null && !bo.getFarmId().equals(entity.getFarmId())) {
            throw new BusinessException(409, "moving a field between farms requires a dedicated audited maintenance operation");
        }

        String geomInput = bo.getGeom();
        if (StringUtils.hasText(geomInput)) {
            geomInput = spatialServiceAreaService.requireWithinOrExplicitClip(geomInput, false);
        }
        BeanUtil.copyProperties(bo, entity, CopyOptions.create().setIgnoreNullValue(true).setIgnoreProperties("geom", "nutrientList"));
        if (StringUtils.hasText(bo.getCropType())) {
            entity.setCropType(bo.getCropType().trim());
        }
        entity.setGeom(null);
        entity.setUpdateTime(new Date());
        if (bo.getTestOnly() != null) {
            entity.setTestOnly(Boolean.TRUE.equals(bo.getTestOnly()));
            entity.setTestRunId(normalizeTestRunId(bo.getTestRunId(), entity.getTestOnly()));
        }
        this.updateById(entity);

        if (geomInput != null) {
            applyGeomChange(entity.getId(), geomInput);
        }

        if (bo.getNutrientList() != null && !bo.getNutrientList().isEmpty()) {
            createNutrientListIfPresent(entity.getId(), bo.getNutrientList());
        }
    }

    /**
     * geom 为 null 时不处理；空字符串表示清空；非空字符串为 GeoJSON Geometry。
     */
    private void applyGeomChange(Long fieldId, String geom) {
        if (geom == null) {
            return;
        }
        if (!StringUtils.hasText(geom)) {
            this.baseMapper.clearGeom(fieldId);
            return;
        }
        int updated = this.baseMapper.updateGeom(fieldId, geom.trim());
        if (updated <= 0) {
            throw new BusinessException(500, "failed to update field geometry");
        }
        this.baseMapper.refreshAreaById(fieldId);
    }

    private TbSoilField buildFieldEntityFromBo(SoilFieldBO bo) {
        TbSoilField entity = new TbSoilField();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity, "geom", "nutrientList");
        if (!StringUtils.hasText(entity.getCropType())) {
            entity.setCropType("1");
        }
        entity.setGeom(null);
        return entity;
    }

    private void createNutrientListIfPresent(Long fieldId, List<SoilNutrientBO> nutrientList) {
        if (nutrientList == null || nutrientList.isEmpty()) {
            return;
        }
        List<SoilNutrientBO> usable = nutrientList.stream()
                .filter(item -> item != null && hasNutrientPayload(item)).toList();
        if (!usable.isEmpty()) soilNutrientService.createSamplingDataset(fieldId, usable);
    }

    private boolean hasNutrientPayload(SoilNutrientBO item) {
        return item.getLongitude() != null
                || item.getLatitude() != null
                || item.getPh() != null
                || item.getOrganicMatterGKg() != null
                || item.getAvailableKMgKg() != null
                || item.getAvailablePMgKg() != null
                || item.getTotalNGKg() != null
                || item.getTotalKGKg() != null
                || item.getTotalPGKg() != null
                || item.getAlkaliNMgKg() != null
                || StringUtils.hasText(item.getAdminCodeNo())
                || item.getRawNo() != null;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    @CacheEvict(cacheNames = "screen:field-list", allEntries = true)
    public boolean removeById(Serializable id) {
        TbSoilField field = this.getById(id);
        if (field == null) {
            throw new BusinessException(404, "soil field not found");
        }
        Long fieldId = field.getId();
        farmScopeService.requireFieldAccess(field.getFarmId(), fieldId);
        long profileCount = soilFieldProfileMapper.selectCount(
                new LambdaQueryWrapper<TbSoilFieldProfile>().eq(TbSoilFieldProfile::getFieldId, fieldId));
        long farmingRecordCount = soilFieldFarmingRecordMapper.selectCount(
                new LambdaQueryWrapper<TbSoilFieldFarmingRecord>().eq(TbSoilFieldFarmingRecord::getFieldId, fieldId));
        long metricHistoryCount = soilFieldMetricHistoryMapper.selectCount(
                new LambdaQueryWrapper<TbSoilFieldMetricHistory>().eq(TbSoilFieldMetricHistory::getFieldId, fieldId));
        if (profileCount > 0 || farmingRecordCount > 0 || metricHistoryCount > 0) {
            throw new BusinessException(409, "field has archive, operation, or indicator history and cannot be deleted");
        }
        return super.removeById(id);
    }

    @Override
    public List<SoilFieldVO> listAllWithCondition(SoilFieldQuery query) {
        requireQueryFarm(query);
        return getVoList(this.list(buildListWrapper(query)));
    }

    @Override
    public PageResult<SoilFieldVO> listByPage(SoilFieldQuery query) {
        requireQueryFarm(query);
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<TbSoilField> page = new Page<>(pageNum, pageSize);
        Page<TbSoilField> pageInfo = this.page(page, buildListWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    @Override
    public SoilFieldVO getDetailById(Long id, Boolean withNutrient) {
        Long farmId = farmScopeService.requireFarmLinkedField(id);
        withNutrient = Optional.ofNullable(withNutrient).orElse(false);
        SoilFieldVO soilFieldVO = this.baseMapper.selectDetailById(id);
        if (soilFieldVO != null && !farmId.equals(soilFieldVO.getFarmId())) {
            throw new BusinessException(404, "soil field not found");
        }
        if (soilFieldVO != null && withNutrient) {
            soilFieldVO.setNutrientList(this.baseMapper.selectNutrientListByFieldId(id));
        }
        return soilFieldVO;
    }

    private LambdaQueryWrapper<TbSoilField> buildListWrapper(SoilFieldQuery query) {
        LambdaQueryWrapper<TbSoilField> wrapper = new LambdaQueryWrapper<>();
        wrapper.select(
                TbSoilField::getId,
                TbSoilField::getCode,
                TbSoilField::getName,
                TbSoilField::getCreateTime,
                TbSoilField::getUpdateTime,
                TbSoilField::getRemark,
                TbSoilField::getCreateBy,
                TbSoilField::getUpdateBy,
                TbSoilField::getCropType,
                TbSoilField::getArea,
                TbSoilField::getFarmId,
                TbSoilField::getScopeStatus,
                TbSoilField::getTestOnly,
                TbSoilField::getTestRunId
        );
        if (query == null || !Boolean.TRUE.equals(query.getIncludeTestOnly())) {
            wrapper.eq(TbSoilField::getTestOnly, false);
        }
        if (query == null) {
            return wrapper;
        }
        wrapper.eq(TbSoilField::getFarmId, query.getFarmId());
        if (query.getDisplaySequence() != null) {
            wrapper.apply("id IN (SELECT id FROM (SELECT id,row_number() OVER (ORDER BY id) display_sequence FROM tb_soil_field WHERE test_only=false AND farm_id={0}) ordered_fields WHERE display_sequence={1})",query.getFarmId(),query.getDisplaySequence());
        }
        wrapper.like(StringUtils.hasText(query.getCode()), TbSoilField::getCode, query.getCode());
        wrapper.like(StringUtils.hasText(query.getName()), TbSoilField::getName, query.getName());
        wrapper.eq(StringUtils.hasText(query.getCropType()), TbSoilField::getCropType, query.getCropType());
        wrapper.ge(query.getMinArea() != null, TbSoilField::getArea, query.getMinArea());
        wrapper.le(query.getMaxArea() != null, TbSoilField::getArea, query.getMaxArea());
        wrapper.orderByAsc(TbSoilField::getId);
        return wrapper;
    }

    private void requireQueryFarm(SoilFieldQuery query) {
        if (query == null) {
            throw new BusinessException(400, "farmId is required");
        }
        query.setFarmId(farmScopeService.requireActiveFarm(query.getFarmId()));
    }

    private String normalizeTestRunId(String value, Boolean testOnly) {
        if (!Boolean.TRUE.equals(testOnly)) {
            return null;
        }
        if (!StringUtils.hasText(value)) {
            throw new BusinessException(400, "TEST_ONLY field requires testRunId");
        }
        String normalized = value.trim();
        if (!normalized.matches("[a-z0-9][a-z0-9-]{5,127}")) {
            throw new BusinessException(400, "testRunId must match [a-z0-9][a-z0-9-]{5,127}");
        }
        return normalized;
    }

    @Override
    public SoilFieldVO getVO(TbSoilField source) {
        if (source == null) {
            return null;
        }
        SoilFieldVO vo = new SoilFieldVO();
        BeanUtil.copyProperties(source, vo);
        vo.setDisplaySequence(this.baseMapper.selectDisplaySequence(source.getId()));
        return vo;
    }

    @Override
    public List<SoilFieldVO> getVoList(List<TbSoilField> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
