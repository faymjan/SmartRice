package com.smartrice.gis.service.impl;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.cultivation.CultivationBatchPreflightBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.vo.CultivationBatchPreflightVO;
import com.smartrice.gis.service.CultivationBatchPreflightService;
import com.smartrice.gis.service.CultivationSoilEligibilityService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Evaluates every requested field and deliberately never submits a ready subset. */
@Service
public class CultivationBatchPreflightServiceImpl implements CultivationBatchPreflightService {
    @Resource private SamplingDatasetService datasets;
    @Resource private SoilDatasetBindingService bindings;
    @Resource private CultivationSoilEligibilityService eligibility;
    @Resource private FarmScopeService authorization;
    @Resource private com.smartrice.gis.service.PrimarySoilSampleService primarySamples;

    @Override
    public CultivationBatchPreflightVO preflight(CultivationBatchPreflightBO request) {
        if (request == null || request.getFields() == null || request.getFields().isEmpty()) {
            throw new BusinessException(422, "至少选择一个田块");
        }
        CultivationBatchPreflightVO result = new CultivationBatchPreflightVO();
        result.setSelectedFieldCount(request.getFields().size());
        Set<Long> unique = new HashSet<>();
        Set<Long> primaryIdentities = new HashSet<>();
        for (CultivationBatchPreflightBO.FieldSelection selection : request.getFields()) {
            CultivationBatchPreflightVO.FieldReadiness row = new CultivationBatchPreflightVO.FieldReadiness();
            row.setFieldId(selection == null ? null : selection.getFieldId());
            if (selection == null || selection.getFieldId() == null || !unique.add(selection.getFieldId())) {
                row.setStatus("FIELD_CONTEXT_INVALID"); row.setBlockedReason("田块为空或重复"); result.getFields().add(row); continue;
            }
            try {
                authorization.requireFieldAccess(request.getFarmId(), selection.getFieldId());
                var primary = primarySamples.find(selection.getFieldId());
                if (primary != null) {
                    row.setPrimarySample(primary);
                    if (!primaryIdentities.add(primary.getId())) {
                        row.setStatus("DUPLICATE_PRIMARY_SAMPLE");
                        row.setBlockedReason("同一真实采样点不能作为多个田块的 primary");
                    } else {
                        var readiness = primarySamples.executionReadiness(selection.getFieldId(), primary);
                        row.setSoilExecutionReadiness(readiness);
                        row.setStatus(readiness.getStatus());
                        if (readiness.getStatus().startsWith("READY_")) {
                            result.setReadyFieldCount(result.getReadyFieldCount() + 1);
                        } else {
                            row.setBlockedReason("primary 已绑定；栽培执行缺少实测输入："
                                    + String.join(",", readiness.getMissingVariables()));
                        }
                    }
                    result.getFields().add(row);
                    continue;
                }
                SoilDatasetBindingVO current = bindings.requireCurrent(selection.getFieldId());
                if (selection.getSamplingDatasetId() != null
                        && !selection.getSamplingDatasetId().equals(current.getDatasetId())) {
                    row.setStatus("DATASET_NOT_CURRENTLY_BOUND");
                    row.setBlockedReason("所选数据集不是该田块当前显式绑定");
                } else {
                    SamplingDataset dataset = datasets.requireActiveForField(current.getDatasetId(), selection.getFieldId());
                    if (request.getFarmId() == null || !request.getFarmId().equals(dataset.getFarmId())) {
                        throw new BusinessException(422, "采样数据集与请求农场不一致");
                    }
                    row.setSamplingDatasetId(dataset.getId()); row.setSamplingDate(dataset.getSamplingDate());
                    row.setPointCount(dataset.getPointCount()); row.setValidationStatus(dataset.getValidationStatus());
                    row.setSourceSummary(dataset.getSourceType() + (dataset.getSourceReference() == null ? "" : " · " + dataset.getSourceReference()));
                    var readiness = eligibility.evaluate(selection.getFieldId(), dataset.getId(), false);
                    row.setSoilExecutionReadiness(readiness);
                    String soilStatus = readiness.getStatus();
                    if (soilStatus.startsWith("READY_")) { row.setStatus("READY_WITH_DATASET"); result.setReadyFieldCount(result.getReadyFieldCount() + 1); }
                    else { row.setStatus("DATASET_INVALID"); row.setBlockedReason(soilStatus); }
                }
            } catch (BusinessException exception) {
                row.setStatus("FIELD_CONTEXT_INVALID"); row.setBlockedReason(exception.getMessage());
            }
            result.getFields().add(row);
        }
        result.setBatchSubmitAllowed(result.getReadyFieldCount() == result.getSelectedFieldCount());
        return result;
    }
}
