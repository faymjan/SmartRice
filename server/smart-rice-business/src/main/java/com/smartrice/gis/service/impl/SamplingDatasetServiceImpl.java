package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SamplingDatasetMapper;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.domain.TbSoilField;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.models.vo.SamplingDatasetVO;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

/** Creates a logical import/manual-entry batch before its points are persisted. */
@Service
public class SamplingDatasetServiceImpl implements SamplingDatasetService {
    @Resource private SamplingDatasetMapper mapper;
    @Resource private SoilFieldMapper soilFieldMapper;
    @Resource private FarmScopeService farmScopeService;
    @Resource private ObjectMapper objectMapper;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public SamplingDataset createAndFinalize(Long fieldId, List<SoilNutrientBO> points) {
        if (fieldId == null || points == null || points.isEmpty()) {
            throw new BusinessException(422, "采样批次必须包含明确田块和至少一个采样点");
        }
        Long farmId = farmScopeService.requireFarmLinkedField(fieldId);
        TbSoilField field = soilFieldMapper.selectById(fieldId);
        if (field == null || !Objects.equals(farmId, field.getFarmId())) {
            throw new BusinessException(422, "采样田块或农场上下文无效");
        }
        if (points.stream().anyMatch(p -> p == null || (p.getFieldId() != null && !fieldId.equals(p.getFieldId())))) {
            throw new BusinessException(422, "一个采样批次不得跨田块");
        }
        LocalDate samplingDate = requireConsistent(points, SoilNutrientBO::getSamplingDate, "采样日期");
        String sourceType = requireConsistentText(points, SoilNutrientBO::getSourceType, "来源类型");
        String sourceReference = requireConsistentText(points, SoilNutrientBO::getSourceReference, "来源凭据");
        SamplingDataset dataset = new SamplingDataset();
        dataset.setId(IdWorker.getId());
        dataset.setFarmId(farmId);
        dataset.setFieldId(fieldId);
        dataset.setDatasetName(sourceReference);
        dataset.setSamplingDate(samplingDate);
        dataset.setSourceType(sourceType);
        dataset.setSourceReference(sourceReference);
        dataset.setProvenance(json(Map.of(
                "sourceType", sourceType,
                "sourceReference", sourceReference,
                "samplingDate", samplingDate.toString(),
                "fieldId", fieldId.toString(),
                "farmId", farmId.toString())));
        dataset.setDatasetChecksum(checksum(points));
        dataset.setPointCount(points.size());
        dataset.setStatus("STAGING");
        dataset.setValidationStatus("PENDING");
        dataset.setCreatedBy(farmScopeService.currentUserId());
        dataset.setCreatedAt(new Date()); dataset.setUpdatedAt(new Date());
        if (mapper.insert(dataset) != 1) throw new BusinessException(500, "采样批次创建失败");
        // Point persistence is performed by the caller in the same transaction.
        return dataset;
    }

    /** Called only after every point insert succeeded in the surrounding transaction. */
    @Override
    public void finalizeActive(SamplingDataset dataset) {
        if (dataset == null || dataset.getPointCount() == null || dataset.getPointCount() < 1) {
            throw new BusinessException(422, "空采样批次不能生效");
        }
        dataset.setStatus("ACTIVE"); dataset.setValidationStatus("VALID"); dataset.setUpdatedAt(new Date());
        if (mapper.updateById(dataset) != 1) throw new BusinessException(500, "采样批次完成状态保存失败");
    }

    @Override
    public List<SamplingDataset> listAvailable(Long fieldId) {
        farmScopeService.requireFarmLinkedField(fieldId);
        return mapper.selectAvailableByField(fieldId);
    }

    @Override public SamplingDataset requireActiveForField(Long datasetId, Long fieldId) {
        Long farmId = farmScopeService.requireFarmLinkedField(fieldId);
        SamplingDataset result = datasetId == null ? null : mapper.selectActiveForField(datasetId, fieldId);
        if (result == null || !Objects.equals(farmId, result.getFarmId())) {
            throw new BusinessException(422, "所选采样批次无效或不属于该田块");
        }
        long pointCount = mapper.countBoundPoints(result.getId(), fieldId);
        if (pointCount < 1 || result.getPointCount() == null || pointCount != result.getPointCount()) {
            throw new BusinessException(422, "所选采样批次为空或成员计数不一致");
        }
        return result;
    }

    @Override
    public SamplingDatasetVO detail(Long datasetId) {
        SamplingDataset dataset = mapper.selectById(datasetId);
        if (dataset == null) throw new BusinessException(404, "采样数据集不存在");
        farmScopeService.requireFieldAccess(dataset.getFarmId(), dataset.getFieldId());
        return toVo(dataset);
    }

    @Override
    public List<SamplingDatasetVO> listAvailableForFarm(Long farmId) {
        Long scopedFarm = farmScopeService.requireActiveFarm(farmId);
        return mapper.selectAvailableByFarm(scopedFarm).stream().map(this::toVo).toList();
    }

    @Override
    public SamplingDatasetVO toVo(SamplingDataset dataset) {
        SamplingDatasetVO vo = new SamplingDatasetVO();
        vo.setDatasetId(dataset.getId());
        vo.setDatasetName(dataset.getDatasetName());
        vo.setFarmId(dataset.getFarmId());
        vo.setFieldId(dataset.getFieldId());
        vo.setSeasonId(dataset.getSeasonId());
        vo.setSamplingDate(dataset.getSamplingDate());
        vo.setSampleCount(dataset.getPointCount());
        vo.setSourceType(dataset.getSourceType());
        vo.setSourceReference(dataset.getSourceReference());
        vo.setProvenance(readMap(dataset.getProvenance()));
        vo.setStatus(dataset.getStatus());
        vo.setValidationStatus(dataset.getValidationStatus());
        long actualPointCount = mapper.countBoundPoints(dataset.getId(), dataset.getFieldId());
        boolean valid = "ACTIVE".equals(dataset.getStatus()) && "VALID".equals(dataset.getValidationStatus())
                && actualPointCount > 0 && dataset.getPointCount() != null
                && actualPointCount == dataset.getPointCount();
        vo.setValidForCultivation(valid);
        vo.setValidationReason(valid ? null : "DATASET_INACTIVE_EMPTY_OR_INVALID");
        return vo;
    }

    private String checksum(List<SoilNutrientBO> points) {
        try {
            String canonical = points.stream().sorted(Comparator.comparing(p -> String.valueOf(p.getRawNo())))
                    .map(p -> String.join("|", String.valueOf(p.getRawNo()), String.valueOf(p.getLongitude()),
                            String.valueOf(p.getLatitude()), String.valueOf(p.getOrganicMatterGKg()), String.valueOf(p.getTotalNGKg())))
                    .reduce("", (a, b) -> a + "\n" + b);
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(canonical.getBytes(StandardCharsets.UTF_8));
            StringBuilder out = new StringBuilder(); for (byte b : hash) out.append(String.format("%02x", b)); return out.toString();
        } catch (Exception e) { throw new BusinessException(500, "采样批次标识生成失败"); }
    }

    private <T> T requireConsistent(List<SoilNutrientBO> points,
                                    java.util.function.Function<SoilNutrientBO, T> getter,
                                    String label) {
        T first = getter.apply(points.get(0));
        if (first == null || points.stream().map(getter).anyMatch(value -> !Objects.equals(first, value))) {
            throw new BusinessException(422, label + "必须明确且在同一采样批次内一致");
        }
        return first;
    }

    private String requireConsistentText(List<SoilNutrientBO> points,
                                         java.util.function.Function<SoilNutrientBO, String> getter,
                                         String label) {
        String first = requireConsistent(points, getter, label);
        if (first.isBlank()) throw new BusinessException(422, label + "不能为空");
        return first.trim();
    }

    private String json(Object value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (Exception error) { throw new BusinessException(500, "采样数据集 provenance 保存失败"); }
    }

    private Map<String, Object> readMap(String value) {
        if (value == null || value.isBlank()) return new LinkedHashMap<>();
        try { return objectMapper.readValue(value, new TypeReference<>() { }); }
        catch (Exception error) { return new LinkedHashMap<>(); }
    }
}
