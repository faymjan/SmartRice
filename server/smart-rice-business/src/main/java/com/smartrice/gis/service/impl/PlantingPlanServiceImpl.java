package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.PlantingPlanFieldMapper;
import com.smartrice.gis.mapper.PlantingPlanMapper;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PolygonFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanBO;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanQuery;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.domain.TbPlantingPlanField;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.enums.PlantingPlanStatusEnum;
import com.smartrice.gis.models.vo.PlantingPlanFieldVO;
import com.smartrice.gis.models.vo.PlantingPlanVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.service.PlantingPlanService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.constants.UserRoleConstants;
import cn.dev33.satoken.stp.StpUtil;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.beans.BeanUtils;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

@Service
public class PlantingPlanServiceImpl extends ServiceImpl<PlantingPlanMapper, TbPlantingPlan>
        implements PlantingPlanService {

    @Resource
    private PlantingPlanFieldMapper plantingPlanFieldMapper;

    @Resource
    private com.smartrice.gis.mapper.SoilFieldMapper soilFieldMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private SpatialServiceAreaService spatialServiceAreaService;

    @Resource
    private SamplingDatasetService samplingDatasetService;

    @Resource
    private SoilDatasetBindingService soilDatasetBindingService;

    @Resource
    private com.smartrice.gis.service.PrimarySoilSampleService primarySoilSampleService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long createPlantingPlan(PlantingPlanBO bo) {
        Long farmId = requireOptionalFarm(bo.getFarmId());
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        if (StringUtils.hasText(bo.getSelectionGeom())) {
            bo.setSelectionGeom(spatialServiceAreaService.requireWithinOrExplicitClip(
                    bo.getSelectionGeom(), Boolean.TRUE.equals(bo.getClipConfirmed())));
        }
        TbPlantingPlan entity = buildPlanEntity(bo, new TbPlantingPlan());
        entity.setFarmId(farmId);
        entity.setScopeStatus("VALID");
        if (farmId != null) {
            entity.setFarmScopeVersion(farmScopeService.boundaryVersion(farmId));
            entity.setFarmScopeHash(farmScopeService.boundaryHash(farmId));
        }
        entity.setServiceAreaCode(serviceArea.getAreaCode());
        entity.setServiceAreaVersion(serviceArea.getBoundaryVersion());
        entity.setServiceAreaHash(serviceArea.getBoundaryHash());
        entity.setOwnerUserId(farmScopeService.currentUserId());
        entity.setOwnerResolutionStatus("VERIFIED_CURRENT_PRINCIPAL");
        entity.setStatus(PlantingPlanStatusEnum.DRAFT.getCode());
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
        savePlanFields(entity.getId(), bo.getFieldIds(), bo.getSamplingDatasetBindings());
        updateSelectionGeomIfPresent(entity.getId(), bo.getSelectionGeom());
        return entity.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updatePlantingPlan(PlantingPlanBO bo) {
        TbPlantingPlan entity = requireEditablePlan(bo.getId());
        Long farmId = requireOptionalFarm(bo.getFarmId());
        if (!Objects.equals(entity.getFarmId(), farmId)) {
            throw new BusinessException(409, "a planting plan cannot be moved between farms");
        }
        if (StringUtils.hasText(bo.getSelectionGeom())) {
            bo.setSelectionGeom(spatialServiceAreaService.requireWithinOrExplicitClip(
                    bo.getSelectionGeom(), Boolean.TRUE.equals(bo.getClipConfirmed())));
        }
        buildPlanEntity(bo, entity);
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        if (farmId != null) {
            entity.setFarmScopeVersion(farmScopeService.boundaryVersion(farmId));
            entity.setFarmScopeHash(farmScopeService.boundaryHash(farmId));
        }
        entity.setServiceAreaCode(serviceArea.getAreaCode());
        entity.setServiceAreaVersion(serviceArea.getBoundaryVersion());
        entity.setServiceAreaHash(serviceArea.getBoundaryHash());
        entity.setUpdateTime(new Date());
        this.updateById(entity);
        plantingPlanFieldMapper.deleteByPlanId(entity.getId());
        savePlanFields(entity.getId(), bo.getFieldIds(), bo.getSamplingDatasetBindings());
        updateSelectionGeomIfPresent(entity.getId(), bo.getSelectionGeom());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void deletePlantingPlan(Long id) {
        TbPlantingPlan entity = this.getById(id);
        if (entity == null) {
            throw new BusinessException(404, "种植方案不存在");
        }
        farmScopeService.requirePlantingPlanAccess(id);
        if (!PlantingPlanStatusEnum.isDeletable(entity.getStatus())) {
            throw new BusinessException(400, "分析中的方案不可删除");
        }
        plantingPlanFieldMapper.deleteByPlanId(id);
        this.removeById(id);
    }

    @Override
    public PlantingPlanVO getDetailById(Long id) {
        TbPlantingPlan entity = this.getById(id);
        if (entity == null) {
            return null;
        }
        farmScopeService.requirePlantingPlanAccess(id);
        PlantingPlanVO vo = toVo(entity);
        vo.setFields(loadPlanFieldVoList(id));
        return vo;
    }

    @Override
    public PageResult<PlantingPlanVO> listByPage(PlantingPlanQuery query) {
        Long farmId = query == null ? null : query.getFarmId();
        if (farmId != null) farmScopeService.requireAuthorizedFarm(farmId);
        int pageNum = query == null || query.getPageNum() == null ? 1 : query.getPageNum();
        int pageSize = query == null || query.getPageSize() == null ? 10 : query.getPageSize();
        Page<TbPlantingPlan> page = new Page<>(pageNum, pageSize);
        LambdaQueryWrapper<TbPlantingPlan> wrapper = buildListWrapper(query)
                .eq(TbPlantingPlan::getScopeStatus, "VALID");
        if (farmId != null) wrapper.eq(TbPlantingPlan::getFarmId, farmId);
        if (!isAdmin()) wrapper.eq(TbPlantingPlan::getOwnerUserId, farmScopeService.currentUserId());
        wrapper.isNotNull(TbPlantingPlan::getOwnerUserId)
                .ne(TbPlantingPlan::getOwnerResolutionStatus, "UNRESOLVED_LEGACY");
        Page<TbPlantingPlan> pageInfo = this.page(page, wrapper);
        List<PlantingPlanVO> rows = getVoList(pageInfo.getRecords());
        return PageResult.success(rows, pageInfo.getTotal());
    }

    @Override
    public List<ScreenSoilFieldVO> queryFieldsByBbox(BboxFieldQuery query) {
        validateBbox(query);
        Long farmId = null;
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        return this.baseMapper.selectFieldsByBbox(
                farmId,
                serviceArea.getAreaCode(),
                query.getMinLng().doubleValue(),
                query.getMinLat().doubleValue(),
                query.getMaxLng().doubleValue(),
                query.getMaxLat().doubleValue()
        );
    }

    @Override
    public List<ScreenSoilFieldVO> queryFieldsByPolygon(PolygonFieldQuery query) {
        Long farmId = null;
        String geoJson = spatialServiceAreaService.requireWithinOrExplicitClip(
                validatePolygonGeoJson(query.getGeoJson()), false);
        String serviceAreaCode = spatialServiceAreaService.requireAuthoritativeArea().getAreaCode();
        return this.baseMapper.selectFieldsByPolygon(farmId, serviceAreaCode, geoJson);
    }

    private TbPlantingPlan buildPlanEntity(PlantingPlanBO bo, TbPlantingPlan entity) {
        List<Long> fieldIds = normalizeFieldIds(bo.getFieldIds());
        List<SoilFieldCentroidDTO> fields = loadFieldCentroids(fieldIds);
        RepresentativePoint rep = computeRepresentativePoint(fields);

        entity.setPlanName(bo.getPlanName().trim());
        entity.setPlanDesc(StringUtils.hasText(bo.getPlanDesc()) ? bo.getPlanDesc().trim() : "");
        entity.setFieldCount(fields.size());
        entity.setTotalArea(sumArea(fields));
        entity.setPrimaryCropType(rep.primaryCropType());
        entity.setRepLongitude(rep.longitude());
        entity.setRepLatitude(rep.latitude());
        entity.setRepLocation(buildRepLocation(fields));
        entity.setInputParams(writeJson(bo.getInputParams()));
        if (bo.getTestOnly() != null) {
            entity.setTestOnly(Boolean.TRUE.equals(bo.getTestOnly()));
            entity.setTestRunId(normalizeTestRunId(bo.getTestRunId(), entity.getTestOnly()));
        } else if (entity.getId() == null) {
            entity.setTestOnly(false);
            entity.setTestRunId(null);
        }
        if (StringUtils.hasText(bo.getRemark())) {
            entity.setRemark(bo.getRemark().trim());
        }
        return entity;
    }

    private void savePlanFields(Long planId, List<Long> fieldIds, Map<Long, Long> requestedBindings) {
        List<Long> normalized = normalizeFieldIds(fieldIds);
        if (requestedBindings != null && requestedBindings.keySet().stream().anyMatch(id -> !normalized.contains(id))) {
            throw new BusinessException(422, "采样数据集绑定包含未选择田块");
        }
        List<SoilFieldCentroidDTO> fields = loadFieldCentroids(normalized);
        Date now = new Date();
        int sort = 0;
        for (SoilFieldCentroidDTO field : fields) {
            TbPlantingPlanField rel = new TbPlantingPlanField();
            rel.setPlanId(planId);
            rel.setFieldId(field.getId());
            Long datasetId = requestedBindings == null ? null : requestedBindings.get(field.getId());
            if (datasetId == null && primarySoilSampleService.find(field.getId()) == null) {
                datasetId = soilDatasetBindingService.requireCurrent(field.getId()).getDatasetId();
            }
            if (datasetId != null) samplingDatasetService.requireActiveForField(datasetId, field.getId());
            rel.setSamplingDatasetId(datasetId);
            rel.setFieldName(field.getName());
            rel.setFieldCode(field.getCode());
            rel.setCropType(field.getCropType());
            rel.setArea(field.getArea() == null ? BigDecimal.ZERO : field.getArea());
            rel.setSort(sort++);
            rel.setCreateTime(now);
            rel.setUpdateTime(now);
            plantingPlanFieldMapper.insert(rel);
        }
    }

    private List<SoilFieldCentroidDTO> loadFieldCentroids(List<Long> fieldIds) {
        Long farmId = null;
        for (Long fieldId : fieldIds) farmScopeService.requireFieldAccess(farmId, fieldId);
        for (Long fieldId : fieldIds) spatialServiceAreaService.requireFieldWithin(fieldId);
        String serviceAreaCode = spatialServiceAreaService.requireAuthoritativeArea().getAreaCode();
        List<SoilFieldCentroidDTO> fields = this.baseMapper.selectFieldCentroidsByIds(
                farmId, serviceAreaCode, fieldIds);
        if (fields == null || fields.size() != fieldIds.size()) {
            throw new BusinessException(400, "存在无效田块，请重新选择");
        }
        Map<Long, SoilFieldCentroidDTO> map = fields.stream()
                .collect(Collectors.toMap(SoilFieldCentroidDTO::getId, f -> f, (a, b) -> a, LinkedHashMap::new));
        List<SoilFieldCentroidDTO> ordered = new ArrayList<>();
        for (Long fieldId : fieldIds) {
            SoilFieldCentroidDTO item = map.get(fieldId);
            if (item != null) {
                ordered.add(item);
            }
        }
        return ordered;
    }

    private Long requireOptionalFarm(Long farmId) {
        if (farmId == null) return null;
        farmScopeService.requireAuthorizedFarm(farmId);
        return farmId;
    }

    private boolean isAdmin() {
        try { return StpUtil.hasRole(UserRoleConstants.ADMIN); }
        catch (Exception ignored) { return false; }
    }

    private RepresentativePoint computeRepresentativePoint(List<SoilFieldCentroidDTO> fields) {
        BigDecimal totalArea = sumArea(fields);
        if (totalArea.compareTo(BigDecimal.ZERO) <= 0) {
            throw new BusinessException(400, "选中田块面积无效");
        }
        BigDecimal weightedLng = BigDecimal.ZERO;
        BigDecimal weightedLat = BigDecimal.ZERO;
        for (SoilFieldCentroidDTO field : fields) {
            BigDecimal area = field.getArea() == null ? BigDecimal.ZERO : field.getArea();
            if (field.getCenterLng() != null) {
                weightedLng = weightedLng.add(field.getCenterLng().multiply(area));
            }
            if (field.getCenterLat() != null) {
                weightedLat = weightedLat.add(field.getCenterLat().multiply(area));
            }
        }
        BigDecimal lng = weightedLng.divide(totalArea, 8, RoundingMode.HALF_UP);
        BigDecimal lat = weightedLat.divide(totalArea, 8, RoundingMode.HALF_UP);
        String primaryCropType = fields.stream()
                .max(Comparator.comparing(f -> f.getArea() == null ? BigDecimal.ZERO : f.getArea()))
                .map(SoilFieldCentroidDTO::getCropType)
                .orElse(null);
        return new RepresentativePoint(lng, lat, primaryCropType);
    }

    private String buildRepLocation(List<SoilFieldCentroidDTO> fields) {
        if (fields.isEmpty()) {
            return "";
        }
        if (fields.size() <= 3) {
            return fields.stream()
                    .map(SoilFieldCentroidDTO::getName)
                    .filter(StringUtils::hasText)
                    .collect(Collectors.joining("、"));
        }
        String prefix = fields.stream().limit(3)
                .map(SoilFieldCentroidDTO::getName)
                .filter(StringUtils::hasText)
                .collect(Collectors.joining("、"));
        return prefix + " 等" + fields.size() + "块田";
    }

    private BigDecimal sumArea(List<SoilFieldCentroidDTO> fields) {
        return fields.stream()
                .map(f -> f.getArea() == null ? BigDecimal.ZERO : f.getArea())
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private List<Long> normalizeFieldIds(List<Long> fieldIds) {
        if (fieldIds == null || fieldIds.isEmpty()) {
            throw new BusinessException(400, "请至少选择一个田块");
        }
        return fieldIds.stream().filter(Objects::nonNull).distinct().collect(Collectors.toList());
    }

    private TbPlantingPlan requireEditablePlan(Long id) {
        TbPlantingPlan entity = this.getById(id);
        if (entity == null) {
            throw new BusinessException(404, "种植方案不存在");
        }
        farmScopeService.requirePlantingPlanAccess(id);
        if (!PlantingPlanStatusEnum.isEditable(entity.getStatus())) {
            throw new BusinessException(400, "当前状态不可编辑");
        }
        return entity;
    }

    private void updateSelectionGeomIfPresent(Long planId, String selectionGeom) {
        if (StringUtils.hasText(selectionGeom)) {
            this.baseMapper.updateSelectionGeom(planId, selectionGeom);
        }
    }

    private List<PlantingPlanFieldVO> loadPlanFieldVoList(Long planId) {
        LambdaQueryWrapper<TbPlantingPlanField> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(TbPlantingPlanField::getPlanId, planId)
                .orderByAsc(TbPlantingPlanField::getSort);
        return plantingPlanFieldMapper.selectList(wrapper).stream().map(item -> {
            PlantingPlanFieldVO vo = new PlantingPlanFieldVO();
            vo.setId(item.getId());
            vo.setFieldId(item.getFieldId());
            vo.setSamplingDatasetId(item.getSamplingDatasetId());
            vo.setFieldName(item.getFieldName());
            vo.setFieldCode(item.getFieldCode());
            vo.setDisplaySequence(soilFieldMapper.selectDisplaySequence(item.getFieldId()));
            vo.setCropType(item.getCropType());
            vo.setArea(item.getArea());
            vo.setSort(item.getSort());
            return vo;
        }).toList();
    }

    private LambdaQueryWrapper<TbPlantingPlan> buildListWrapper(PlantingPlanQuery query) {
        LambdaQueryWrapper<TbPlantingPlan> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper.eq(TbPlantingPlan::getTestOnly, false)
                    .orderByDesc(TbPlantingPlan::getCreateTime);
        }
        if (!Boolean.TRUE.equals(query.getIncludeTestOnly())) {
            wrapper.eq(TbPlantingPlan::getTestOnly, false);
        }
        wrapper.like(StringUtils.hasText(query.getPlanName()), TbPlantingPlan::getPlanName, query.getPlanName());
        wrapper.eq(StringUtils.hasText(query.getStatus()), TbPlantingPlan::getStatus, query.getStatus());
        wrapper.ge(query.getCreateTimeStart() != null, TbPlantingPlan::getCreateTime, query.getCreateTimeStart());
        wrapper.le(query.getCreateTimeEnd() != null, TbPlantingPlan::getCreateTime, query.getCreateTimeEnd());
        wrapper.orderByDesc(TbPlantingPlan::getCreateTime);
        return wrapper;
    }

    private String normalizeTestRunId(String value, Boolean testOnly) {
        if (!Boolean.TRUE.equals(testOnly)) {
            return null;
        }
        if (!StringUtils.hasText(value)) {
            throw new BusinessException(400, "TEST_ONLY plan requires testRunId");
        }
        String normalized = value.trim();
        if (!normalized.matches("[a-z0-9][a-z0-9-]{5,127}")) {
            throw new BusinessException(400, "testRunId must match [a-z0-9][a-z0-9-]{5,127}");
        }
        return normalized;
    }

    private void validateBbox(BboxFieldQuery query) {
        if (query.getMinLng().compareTo(query.getMaxLng()) >= 0
                || query.getMinLat().compareTo(query.getMaxLat()) >= 0) {
            throw new BusinessException(400, "框选范围无效");
        }
    }

    private String validatePolygonGeoJson(String geoJson) {
        if (!StringUtils.hasText(geoJson)) {
            throw new BusinessException(400, "选区几何不能为空");
        }
        String trimmed = geoJson.trim();
        try {
            var node = objectMapper.readTree(trimmed);
            if (!"Polygon".equals(node.path("type").asText())) {
                throw new BusinessException(400, "选区须为 Polygon 类型");
            }
            var coordinates = node.path("coordinates");
            if (!coordinates.isArray() || coordinates.isEmpty()) {
                throw new BusinessException(400, "选区坐标无效");
            }
        } catch (BusinessException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new BusinessException(400, "GeoJSON 格式无效");
        }
        return trimmed;
    }

    private PlantingPlanVO toVo(TbPlantingPlan entity) {
        PlantingPlanVO vo = new PlantingPlanVO();
        BeanUtils.copyProperties(entity, vo, "inputParams", "resultSummary", "resultJson");
        PlantingPlanStatusEnum statusEnum = PlantingPlanStatusEnum.fromCode(entity.getStatus());
        vo.setStatusLabel(statusEnum == null ? entity.getStatus() : statusEnum.getLabel());
        vo.setInputParams(readJsonMap(entity.getInputParams()));
        vo.setResultSummary(readJsonMap(entity.getResultSummary()));
        vo.setResultJson(readJsonMap(entity.getResultJson()));
        return vo;
    }

    private String writeJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value == null ? Collections.emptyMap() : value);
        } catch (JsonProcessingException e) {
            throw new BusinessException(400, "参数 JSON 格式无效");
        }
    }

    private Map<String, Object> readJsonMap(String json) {
        if (!StringUtils.hasText(json)) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (JsonProcessingException e) {
            return null;
        }
    }

    @Override
    public PlantingPlanVO getVO(TbPlantingPlan source) {
        return source == null ? null : toVo(source);
    }

    @Override
    public List<PlantingPlanVO> getVoList(List<TbPlantingPlan> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::toVo).toList();
    }

    private record RepresentativePoint(BigDecimal longitude, BigDecimal latitude, String primaryCropType) {
    }
}
