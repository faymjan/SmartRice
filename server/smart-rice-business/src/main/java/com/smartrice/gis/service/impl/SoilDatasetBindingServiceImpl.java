package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldSamplingBindingMapper;
import com.smartrice.gis.models.bo.cultivation.SoilDatasetBindingBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.domain.SoilFieldSamplingBinding;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.List;
import java.util.Objects;
import java.util.Set;

@Service
public class SoilDatasetBindingServiceImpl implements SoilDatasetBindingService {
    private static final Set<String> PROVENANCE_TYPES = Set.of("EXPLICIT_USER", "AUTHORITATIVE_IMPORT");

    @Resource private SoilFieldSamplingBindingMapper mapper;
    @Resource private SamplingDatasetService datasets;
    @Resource private FarmScopeService farmScopeService;

    @Override
    public SoilDatasetBindingVO current(Long fieldId) {
        farmScopeService.requireFarmLinkedField(fieldId);
        SoilFieldSamplingBinding binding = mapper.selectActiveByField(fieldId);
        return binding == null ? null : render(binding, datasets.requireActiveForField(binding.getSamplingDatasetId(), fieldId));
    }

    @Override
    public SoilDatasetBindingVO requireCurrent(Long fieldId) {
        SoilDatasetBindingVO binding = current(fieldId);
        if (binding == null) throw new BusinessException(422, "该田块尚未显式绑定有效采样数据集");
        return binding;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public SoilDatasetBindingVO bind(Long fieldId, SoilDatasetBindingBO request) {
        if (request == null || request.getDatasetId() == null) {
            throw new BusinessException(422, "必须明确选择采样数据集");
        }
        String provenanceType = normalize(request.getProvenanceType());
        String provenanceReference = normalize(request.getProvenanceReference());
        if (!PROVENANCE_TYPES.contains(provenanceType) || !StringUtils.hasText(provenanceReference)) {
            throw new BusinessException(422, "绑定必须包含受支持的 provenance 类型和来源说明");
        }
        SamplingDataset dataset = datasets.requireActiveForField(request.getDatasetId(), fieldId);
        SoilFieldSamplingBinding current = mapper.selectActiveByField(fieldId);
        if (current != null && Objects.equals(current.getSamplingDatasetId(), dataset.getId())) {
            return render(current, dataset);
        }
        SoilFieldSamplingBinding replacement = new SoilFieldSamplingBinding();
        replacement.setId(IdWorker.getId());
        replacement.setFarmId(dataset.getFarmId());
        replacement.setFieldId(fieldId);
        replacement.setSamplingDatasetId(dataset.getId());
        replacement.setStatus("ACTIVE");
        replacement.setProvenanceType(provenanceType);
        replacement.setProvenanceReference(provenanceReference);
        replacement.setBoundBy(farmScopeService.currentUserId());
        replacement.setBoundAt(new Date());
        if (current != null) mapper.deactivateCurrent(fieldId, null);
        if (mapper.insert(replacement) != 1) throw new BusinessException(500, "采样数据集绑定保存失败");
        if (current != null) mapper.linkReplacement(current.getId(), replacement.getId());
        return render(replacement, dataset);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void unbind(Long fieldId) {
        farmScopeService.requireFarmLinkedField(fieldId);
        mapper.deactivateCurrent(fieldId, null);
    }

    @Override
    public List<SoilDatasetBindingVO> summary(Long farmId, List<Long> fieldIds) {
        Long scopedFarm = farmScopeService.requireActiveFarm(farmId);
        if (fieldIds == null || fieldIds.isEmpty()) throw new BusinessException(422, "至少选择一个田块");
        return fieldIds.stream().filter(Objects::nonNull).distinct().map(fieldId -> {
            farmScopeService.requireFieldAccess(scopedFarm, fieldId);
            SoilDatasetBindingVO current = current(fieldId);
            if (current != null) return current;
            SoilDatasetBindingVO unbound = new SoilDatasetBindingVO();
            unbound.setFarmId(scopedFarm);
            unbound.setFieldId(fieldId);
            unbound.setStatus("UNBOUND");
            unbound.setValidForCultivation(false);
            unbound.setValidationReason("EXPLICIT_BINDING_REQUIRED");
            return unbound;
        }).toList();
    }

    private SoilDatasetBindingVO render(SoilFieldSamplingBinding binding, SamplingDataset dataset) {
        SoilDatasetBindingVO vo = new SoilDatasetBindingVO();
        vo.setBindingId(binding.getId());
        vo.setFarmId(binding.getFarmId());
        vo.setFieldId(binding.getFieldId());
        vo.setDatasetId(binding.getSamplingDatasetId());
        vo.setDatasetName(dataset.getDatasetName());
        vo.setSampleCount(dataset.getPointCount());
        vo.setSourceType(dataset.getSourceType());
        vo.setSourceReference(dataset.getSourceReference());
        vo.setStatus(binding.getStatus());
        vo.setProvenanceType(binding.getProvenanceType());
        vo.setProvenanceReference(binding.getProvenanceReference());
        vo.setBoundAt(binding.getBoundAt());
        vo.setValidForCultivation(true);
        return vo;
    }

    private String normalize(String value) {
        return StringUtils.hasText(value) ? value.trim() : null;
    }
}
