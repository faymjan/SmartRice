package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.CultivationSoilMapper;
import com.smartrice.gis.mapper.PlantingPlanFieldMapper;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.domain.TbPlantingPlanField;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.models.vo.SoilVariableEligibilityVO;
import com.smartrice.gis.service.CultivationSoilEligibilityService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.IdwSoilInterpolator;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.service.SoilDatasetBindingService;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.*;

@Service
public class CultivationSoilEligibilityServiceImpl implements CultivationSoilEligibilityService {
    public static final List<String> REQUIRED_VARIABLES = List.of(
            "organic_matter_g_per_kg", "total_n_g_per_kg");

    @Value("${smart-rice.cultivation.soil.idw.min-samples:3}") private int minSamples;
    @Value("${smart-rice.cultivation.soil.idw.max-neighbors:8}") private int maxNeighbors;
    @Value("${smart-rice.cultivation.soil.idw.max-distance-m:750}") private double maxDistanceM;
    @Value("${smart-rice.cultivation.soil.idw.power:2}") private double power;

    @Resource private CultivationSoilMapper mapper;
    @Resource private PlantingPlanFieldMapper planFieldMapper;
    @Resource private SpatialServiceAreaService serviceArea;
    @Resource private FarmScopeService authorization;
    @Resource private ObjectMapper objectMapper;
    @Resource private SamplingDatasetService samplingDatasetService;
    @Resource private SoilDatasetBindingService soilDatasetBindingService;
    @Resource private com.smartrice.gis.service.PrimarySoilSampleService primarySamples;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public CultivationSoilEligibilityVO evaluate(Long fieldId, boolean persistProvenance) {
        if (fieldId == null) throw new BusinessException(422, "栽培处方必须选择真实田块");
        var primary = primarySamples.find(fieldId);
        if (primary != null) return primarySamples.executionReadiness(fieldId, primary);
        Long datasetId = soilDatasetBindingService.requireCurrent(fieldId).getDatasetId();
        return evaluate(fieldId, datasetId, persistProvenance);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public CultivationSoilEligibilityVO evaluate(Long fieldId, Long datasetId, boolean persistProvenance) {
        if (fieldId == null) throw new BusinessException(422, "栽培处方必须选择真实田块");
        authorization.requireFieldAccess(null, fieldId);
        serviceArea.requireFieldWithin(fieldId);
        var primary = primarySamples.find(fieldId);
        if (primary != null) return primarySamples.executionReadiness(fieldId, primary);
        SamplingDataset dataset = samplingDatasetService.requireActiveForField(datasetId, fieldId);
        String datasetHash = mapper.datasetHash(dataset.getId(), fieldId);
        Map<String, SoilVariableEligibilityVO> variables = new LinkedHashMap<>();
        for (String variable : REQUIRED_VARIABLES) {
            SoilVariableEligibilityVO value = IdwSoilInterpolator.evaluate(variable,
                    mapper.selectSamples(fieldId, dataset.getId(), variable), minSamples,
                    maxNeighbors, maxDistanceM, power, datasetHash);
            variables.put(variable, value);
        }
        List<String> measured = byStatus(variables,"MEASURED");
        List<String> interpolated = byStatus(variables,"INTERPOLATED");
        List<String> failed = variables.entrySet().stream()
                .filter(e -> "BLOCKED".equals(e.getValue().getStatus()))
                .map(Map.Entry::getKey).toList();
        List<String> missing = variables.entrySet().stream()
                .filter(e -> "MISSING".equals(e.getValue().getFailureReason()))
                .map(Map.Entry::getKey).toList();
        String status = failed.isEmpty()
                ? (interpolated.isEmpty() ? "READY_MEASURED" : "READY_WITH_INTERPOLATION")
                : (missing.isEmpty() ? "BLOCKED_INTERPOLATION_QUALITY" : "BLOCKED_MISSING_DATA");
        CultivationSoilEligibilityVO out = new CultivationSoilEligibilityVO(fieldId,status,
                measured,interpolated,missing,failed,variables);
        if (persistProvenance && status.startsWith("READY_")) {
            for (SoilVariableEligibilityVO value : variables.values()) persist(fieldId,value);
        }
        return out;
    }

    @Override
    public CultivationSoilEligibilityVO requireReady(TbPlantingPlan plan) {
        return requireReady(plan, null);
    }

    @Override
    public CultivationSoilEligibilityVO requireReady(TbPlantingPlan plan, Long datasetId) {
        return requireAllReady(plan, datasetId).get(0);
    }

    @Override
    public List<CultivationSoilEligibilityVO> requireAllReady(TbPlantingPlan plan) {
        return requireAllReady(plan, null);
    }

    private List<CultivationSoilEligibilityVO> requireAllReady(TbPlantingPlan plan, Long datasetId) {
        if (plan == null) throw new BusinessException(404,"种植方案不存在");
        authorization.requirePlantingPlanAccess(plan.getId());
        List<TbPlantingPlanField> rows = planFieldMapper.selectList(
                new LambdaQueryWrapper<TbPlantingPlanField>()
                        .eq(TbPlantingPlanField::getPlanId,plan.getId())
                        .orderByAsc(TbPlantingPlanField::getSort));
        if (rows.isEmpty()) throw new BusinessException(422,"栽培处方必须至少绑定一个真实田块");
        if (datasetId != null && rows.size() != 1) {
            throw new BusinessException(409, "多田块分析不能使用单一数据集覆盖逐田块绑定");
        }
        List<String> blocked = new ArrayList<>();
        List<CultivationSoilEligibilityVO> ready = new ArrayList<>();
        for (TbPlantingPlanField row : rows) {
            authorization.requireFieldAccess(plan.getFarmId(),row.getFieldId());
            if (datasetId != null && !datasetId.equals(row.getSamplingDatasetId())) {
                throw new BusinessException(409, "分析请求与播栽方案保存的数据集不一致");
            }
            CultivationSoilEligibilityVO current = row.getSamplingDatasetId() == null
                    ? evaluate(row.getFieldId(), true)
                    : evaluate(row.getFieldId(), row.getSamplingDatasetId(), true);
            if (!current.getStatus().startsWith("READY_")) {
                blocked.add(row.getFieldId() + "[" + String.join(",", current.getFailedInterpolationVariables()) + "]");
            } else {
                ready.add(current);
            }
        }
        if (!blocked.isEmpty()) {
            throw new BusinessException(422,"批量预检未全部通过，整批不提交: "+String.join(";", blocked));
        }
        return ready;
    }

    private List<String> byStatus(Map<String,SoilVariableEligibilityVO> values,String status) {
        return values.entrySet().stream().filter(e -> status.equals(e.getValue().getStatus()))
                .map(Map.Entry::getKey).toList();
    }

    private void persist(Long fieldId, SoilVariableEligibilityVO v) {
        try {
            boolean measured="MEASURED".equals(v.getStatus());
            int inserted = mapper.insertProvenance(IdWorker.getId(),fieldId,v.getVariable(),BigDecimal.valueOf(v.getValue()),v.getUnit(),
                    measured?"MEASURED":"INTERPOLATED",v.getSourceTestId(),v.getInterpolationMethod(),
                    measured?null:objectMapper.writeValueAsString(v.getMethodParams()),
                    objectMapper.writeValueAsString(v.getSourceSampleIds()),v.getSourceSampleCount(),
                    v.getNearestDistanceM()==null?null:BigDecimal.valueOf(v.getNearestDistanceM()),
                    v.getMaxUsedDistanceM()==null?null:BigDecimal.valueOf(v.getMaxUsedDistanceM()),v.getDatasetHash());
            if (inserted != 1) {
                throw new BusinessException(500,"土壤数据 provenance 未持久化");
            }
        } catch (Exception e) {
            if (e instanceof BusinessException be) throw be;
            throw new BusinessException(500,"土壤数据 provenance 持久化失败");
        }
    }
}
