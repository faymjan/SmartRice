package com.smartrice.gis.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.WebConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.mapper.SoilFieldMetricHistoryMapper;
import com.smartrice.gis.mapper.SoilFieldProfileMapper;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.vo.AgronomySummaryVO;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import com.smartrice.gis.models.vo.FieldStatisticVO;
import com.smartrice.gis.models.vo.GrowthStageItemVO;
import com.smartrice.gis.models.vo.PrescriptionSummaryVO;
import com.smartrice.gis.models.vo.ScreenFieldDetailVO;
import com.smartrice.gis.models.vo.ScreenGrowthPhenologyVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.SoilFieldVO;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;
import com.smartrice.gis.models.vo.SoilNutrientVO;
import com.smartrice.gis.models.vo.TraitSummaryVO;
import com.smartrice.gis.service.ScreenService;
import com.smartrice.gis.service.SoilFieldFarmingRecordService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.GrowthStageTemplateService;
import jakarta.annotation.Resource;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * 大屏服务实现子类
 */
@Service
public class ScreenServiceImpl implements ScreenService {
    private static final Set<String> ALLOWED_METRICS = Set.of("leaf_age", "lai", "lni", "spectral_index");

    private static final Map<String, String> CROP_TYPE_LABELS = Map.of(
            "1", "水稻",
            "2", "小麦",
            "3", "玉米"
    );

    @Resource
    private SoilFieldMapper soilFieldMapper;

    @Resource
    private SoilFieldProfileMapper soilFieldProfileMapper;

    @Resource
    private SoilFieldMetricHistoryMapper soilFieldMetricHistoryMapper;

    @Resource
    private SoilFieldFarmingRecordService soilFieldFarmingRecordService;

    @Resource
    private WebConfig webConfig;

    @Resource
    private ObjectMapper objectMapper;

    @Resource private FarmScopeService farmScopeService;

    @Resource private GrowthStageTemplateService growthStageTemplateService;

    @Override
    public FieldStatisticVO queryFieldStatisticData() {
        Long farmId = farmScopeService.requireActiveFarm(null);
        // 业务总数不以 geometry 是否可定位为过滤条件；地图集合使用独立 gate。
        Long total = soilFieldMapper.selectCount(new com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<com.smartrice.gis.models.domain.TbSoilField>()
                .eq(com.smartrice.gis.models.domain.TbSoilField::getFarmId, farmId)
                .eq(com.smartrice.gis.models.domain.TbSoilField::getTestOnly, false));
        Long locatableTotal = Optional.ofNullable(soilFieldMapper.countLocatableFields(farmId)).orElse(0L);
        Long spatialIssueTotal = Math.max(0L, total - locatableTotal);
        Double totalAreaInMeter = soilFieldMapper.getSoilFieldSumArea(farmId);
        Long areaScopeCount = Optional.ofNullable(soilFieldMapper.countFieldsWithBusinessArea(farmId)).orElse(0L);
        boolean completeBusinessArea = total.equals(areaScopeCount);
        return FieldStatisticVO.builder()
                .total(total)
                .locatableTotal(locatableTotal)
                .spatialIssueTotal(spatialIssueTotal)
                .totalArea(totalAreaInMeter)
                .areaScopeCount(areaScopeCount)
                .areaSource("BUSINESS_FIELD_AREA")
                .areaLabel(completeBusinessArea ? "总面积" : "已登记面积")
                .build();
    }

    @Override
    @Cacheable(
            cacheNames = "screen:field-list",
            key = "#root.target.buildFieldListCacheKey(#query)",
            unless = "#result == null"
    )
    public List<ScreenSoilFieldVO> queryFieldList(SoilFieldQuery query) {
        if (query == null) query = new SoilFieldQuery();
        query.setFarmId(farmScopeService.requireActiveFarm(query.getFarmId()));
        return soilFieldMapper.selectScreenFieldList(query);
    }

    public String buildFieldListCacheKey(SoilFieldQuery query) {
        if (query == null) {
            return "v3|farmId=|code=|name=|cropType=|minArea=|maxArea=";
        }
        String code = StringUtils.hasText(query.getCode()) ? query.getCode().trim() : "";
        String name = StringUtils.hasText(query.getName()) ? query.getName().trim() : "";
        String cropType = StringUtils.hasText(query.getCropType()) ? query.getCropType().trim() : "";
        String minArea = query.getMinArea() == null ? "" : query.getMinArea().stripTrailingZeros().toPlainString();
        String maxArea = query.getMaxArea() == null ? "" : query.getMaxArea().stripTrailingZeros().toPlainString();
        return "v3|farmId=" + (query.getFarmId() == null ? "" : query.getFarmId())
                + "|code=" + code + "|name=" + name + "|cropType=" + cropType
                + "|minArea=" + minArea + "|maxArea=" + maxArea;
    }

    @Override
    public ScreenFieldDetailVO queryFieldDetail(Long id, Boolean withNutrient, Boolean withGeom) {
        if (id == null || id <= 0) {
            throw new BusinessException(400, "地块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(id);
        boolean includeNutrient = Optional.ofNullable(withNutrient).orElse(true);
        boolean includeGeom = Optional.ofNullable(withGeom).orElse(false);

        SoilFieldVO soilField = soilFieldMapper.selectDetailById(id);
        if (soilField == null) {
            throw new BusinessException(404, "地块不存在");
        }

        List<SoilNutrientVO> nutrientList = null;
        if (includeNutrient) {
            nutrientList = soilFieldMapper.selectNutrientListByFieldId(id);
        }

        ScreenFieldDetailVO vo = new ScreenFieldDetailVO();
        vo.setId(soilField.getId());
        vo.setCode(soilField.getCode());
        vo.setDisplaySequence(soilField.getDisplaySequence());
        vo.setName(soilField.getName());
        vo.setCropType(soilField.getCropType());
        vo.setCropTypeLabel(resolveCropTypeLabel(soilField.getCropType()));
        vo.setArea(soilField.getArea());
        vo.setAreaMu(formatAreaMu(soilField.getArea()));
        vo.setNutrientList(nutrientList);
        vo.setDetailPageUrl(webConfig.getFront().buildSoilFieldDetailUrl(soilField.getId()));

        // A redistributed point keeps its original coordinates; it is not the
        // target field's representative location.
        boolean redistributed = nutrientList != null && nutrientList.stream().anyMatch(
                n -> "REDISTRIBUTED_SURPLUS_REAL_SAMPLE".equals(n.getAssignmentType()));
        double[] rep = resolveRepLocation(redistributed ? Collections.emptyList() : nutrientList, soilField.getGeom());
        if (rep != null) {
            vo.setRepLongitude(rep[0]);
            vo.setRepLatitude(rep[1]);
        }
        if (includeGeom && StringUtils.hasText(soilField.getGeom())) {
            vo.setGeom(soilField.getGeom());
        }
        applyPublishedProfile(vo, id);
        return vo;
    }

    @Override
    public List<FieldMetricHistoryPointVO> queryFieldMetricHistory(Long id, String metric, String from, String to) {
        if (id == null || id <= 0) {
            throw new BusinessException(400, "地块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(id);
        validateMetric(metric);
        validateDateRange(from, to);
        SoilFieldVO soilField = soilFieldMapper.selectDetailById(id);
        if (soilField == null) {
            throw new BusinessException(404, "地块不存在");
        }
        return soilFieldMetricHistoryMapper.selectHistoryPoints(id, metric.trim(), from, to);
    }

    @Override
    public List<SoilFieldFarmingRecordVO> queryFieldOperations(Long id) {
        if (id == null || id <= 0) {
            throw new BusinessException(400, "地块 ID 无效");
        }
        farmScopeService.requireFarmLinkedField(id);
        if (soilFieldMapper.selectDetailById(id) == null) {
            throw new BusinessException(404, "地块不存在");
        }
        return soilFieldFarmingRecordService.listByFieldId(id);
    }

    private void validateMetric(String metric) {
        if (!StringUtils.hasText(metric) || !ALLOWED_METRICS.contains(metric.trim())) {
            throw new BusinessException(400, "指标编码无效，允许：leaf_age/lai/lni/spectral_index");
        }
    }

    private void validateDateRange(String from, String to) {
        try {
            LocalDate fromDate = StringUtils.hasText(from) ? LocalDate.parse(from.trim()) : null;
            LocalDate toDate = StringUtils.hasText(to) ? LocalDate.parse(to.trim()) : null;
            if (fromDate != null && toDate != null && fromDate.isAfter(toDate)) {
                throw new BusinessException(400, "开始日期不能晚于结束日期");
            }
        } catch (DateTimeParseException exception) {
            throw new BusinessException(400, "日期格式必须为 YYYY-MM-DD");
        }
    }

    private void applyPublishedProfile(ScreenFieldDetailVO vo, Long fieldId) {
        TbSoilFieldProfile profile = soilFieldProfileMapper.selectCurrentPublishedByFieldId(fieldId);
        if (profile == null) {
            // profile 未持久化（算法/录入尚未产出）时，用生育期模板按日期动态推断，保证生育期展示不空缺
            applyInferredGrowthStages(vo);
            return;
        }
        List<GrowthStageItemVO> growthStages = parseGrowthStages(profile.getGrowthStages());
        if (!growthStages.isEmpty()) {
            vo.setGrowthStages(growthStages);
            vo.setCurrentGrowthStageIndex(resolveCurrentStageIndex(growthStages, profile.getCurrentGrowthStage()));
        }
        TraitSummaryVO traitSummary = buildTraitSummary(profile);
        if (traitSummary != null) {
            vo.setTraitSummary(traitSummary);
        }
        if (StringUtils.hasText(profile.getAgronomyDesc())) {
            AgronomySummaryVO agronomySummary = new AgronomySummaryVO();
            agronomySummary.setDescription(profile.getAgronomyDesc());
            agronomySummary.setUpdatedAt(profile.getUpdateTime());
            vo.setAgronomySummary(agronomySummary);
        }
        PrescriptionSummaryVO prescriptionSummary = buildPrescriptionSummary(profile);
        if (prescriptionSummary != null) {
            vo.setPrescriptionSummary(prescriptionSummary);
        }
    }

    /**
     * profile 缺失时，用生育期模板按当天日期推断生育期阶段并回填到详情 VO。
     * 仅补生育期（确定性数据），遥感长势/处方摘要仍留空，等算法链路产出真实数据。
     */
    private void applyInferredGrowthStages(ScreenFieldDetailVO vo) {
        try {
            ScreenGrowthPhenologyVO phenology = growthStageTemplateService.queryScreenPhenology(vo.getCropType());
            if (phenology == null || phenology.getStages() == null || phenology.getStages().isEmpty()) {
                return;
            }
            List<GrowthStageItemVO> stages = phenology.getStages().stream()
                    .map(item -> new GrowthStageItemVO(item.getCode(), item.getLabel()))
                    .collect(Collectors.toList());
            vo.setGrowthStages(stages);
            if (StringUtils.hasText(phenology.getCurrentStageCode())) {
                vo.setCurrentGrowthStageIndex(resolveCurrentStageIndex(stages, phenology.getCurrentStageCode()));
            }
        } catch (BusinessException ignored) {
            // 未配置模板时静默降级，交给前端 fallback
        }
    }

    private List<GrowthStageItemVO> parseGrowthStages(String json) {
        if (!StringUtils.hasText(json)) {
            return Collections.emptyList();
        }
        try {
            return objectMapper.readValue(json, new TypeReference<List<GrowthStageItemVO>>() {
            });
        } catch (Exception ignored) {
            return Collections.emptyList();
        }
    }

    private Integer resolveCurrentStageIndex(List<GrowthStageItemVO> stages, String currentCode) {
        if (!StringUtils.hasText(currentCode)) {
            return null;
        }
        for (int i = 0; i < stages.size(); i++) {
            GrowthStageItemVO item = stages.get(i);
            if (item != null && currentCode.equals(item.getCode())) {
                return i;
            }
        }
        return null;
    }

    private TraitSummaryVO buildTraitSummary(TbSoilFieldProfile profile) {
        if (profile.getSpectralIndex() == null && profile.getLna() == null && profile.getLai() == null
                && profile.getLeafAge() == null && !StringUtils.hasText(profile.getTraitImageUrl())) {
            return null;
        }
        TraitSummaryVO traitSummary = new TraitSummaryVO();
        traitSummary.setSpectralIndex(profile.getSpectralIndex());
        traitSummary.setLna(profile.getLna());
        traitSummary.setLai(profile.getLai());
        traitSummary.setLeafAge(profile.getLeafAge());
        traitSummary.setImageUrl(profile.getTraitImageUrl());
        return traitSummary;
    }

    private PrescriptionSummaryVO buildPrescriptionSummary(TbSoilFieldProfile profile) {
        if (profile.getNitrogenKg() == null && profile.getMedicineL() == null && profile.getIrrigationMm() == null) {
            return null;
        }
        PrescriptionSummaryVO prescriptionSummary = new PrescriptionSummaryVO();
        prescriptionSummary.setNitrogenKg(profile.getNitrogenKg());
        prescriptionSummary.setMedicineL(profile.getMedicineL());
        prescriptionSummary.setIrrigationMm(profile.getIrrigationMm());
        prescriptionSummary.setSource(StringUtils.hasText(profile.getPrescriptionSource())
                ? profile.getPrescriptionSource() : "manual");
        return prescriptionSummary;
    }

    private String resolveCropTypeLabel(String cropType) {
        if (!StringUtils.hasText(cropType)) {
            return "--";
        }
        String key = cropType.trim();
        return CROP_TYPE_LABELS.getOrDefault(key, key);
    }

    private String formatAreaMu(BigDecimal areaM2) {
        if (areaM2 == null || areaM2.compareTo(BigDecimal.ZERO) <= 0) {
            return "--";
        }
        return areaM2.divide(new BigDecimal("666.6667"), 2, RoundingMode.HALF_UP).toPlainString();
    }

    private double[] resolveRepLocation(List<SoilNutrientVO> nutrientList, String geomJson) {
        if (nutrientList != null && !nutrientList.isEmpty()) {
            SoilNutrientVO first = nutrientList.get(0);
            if (first.getLongitude() != null && first.getLatitude() != null) {
                return new double[]{
                        first.getLongitude().doubleValue(),
                        first.getLatitude().doubleValue()
                };
            }
        }
        return parseGeometryCenter(geomJson);
    }

    private double[] parseGeometryCenter(String geomJson) {
        if (!StringUtils.hasText(geomJson)) {
            return null;
        }
        try {
            JsonNode geometry = objectMapper.readTree(geomJson);
            JsonNode typeNode = geometry.get("type");
            JsonNode coordinates = geometry.get("coordinates");
            if (typeNode == null || coordinates == null || !coordinates.isArray()) {
                return null;
            }
            String type = typeNode.asText();
            JsonNode ring = null;
            if ("Polygon".equalsIgnoreCase(type) && coordinates.size() > 0) {
                ring = coordinates.get(0);
            } else if ("MultiPolygon".equalsIgnoreCase(type) && coordinates.size() > 0) {
                JsonNode firstPoly = coordinates.get(0);
                if (firstPoly != null && firstPoly.isArray() && firstPoly.size() > 0) {
                    ring = firstPoly.get(0);
                }
            }
            if (ring == null || !ring.isArray() || ring.isEmpty()) {
                return null;
            }
            double sumLng = 0;
            double sumLat = 0;
            int count = 0;
            for (JsonNode point : ring) {
                if (point.isArray() && point.size() >= 2) {
                    sumLng += point.get(0).asDouble();
                    sumLat += point.get(1).asDouble();
                    count++;
                }
            }
            if (count == 0) {
                return null;
            }
            return new double[]{sumLng / count, sumLat / count};
        } catch (Exception ignored) {
            return null;
        }
    }
}
