package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFieldMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskField;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.ToolEligibilityService;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.List;
import java.util.Objects;

@Service
public class ToolEligibilityServiceImpl implements ToolEligibilityService {
    @Resource private FarmScopeService authorization;
    @Resource private SpatialServiceAreaService serviceArea;
    @Resource private BusiPrescriptionTaskFieldMapper taskFieldMapper;
    @Resource private BusiPrescriptionTaskFileMapper taskFileMapper;

    @Override
    public void requireTaskEligible(BusiPrescriptionTask task) {
        validateTaskEligibility(task, true);
    }

    /**
     * Result events are dispatched by Redis workers, where there is deliberately
     * no HTTP/Sa-Token request context.  The task was authorized before dispatch;
     * here we re-check the persisted Farm/field/service-area invariants without
     * impersonating a user or widening access.
     */
    @Override
    public void revalidateForResult(BusiPrescriptionTask task) {
        if (task == null) throw new BusinessException(404, "处方任务不存在");
        authorization.revalidateTaskScopeForResult(task);
        validateTaskEligibility(task, false);
    }

    private void validateTaskEligibility(BusiPrescriptionTask task, boolean requireRequestAuthorization) {
        if (task == null) throw new BusinessException(404, "处方任务不存在");
        if (requireRequestAuthorization) {
            authorization.requireTaskAccess(task.getId(), task.getFarmId());
        }
        SpatialServiceAreaVO area = serviceArea.requireAuthoritativeArea();
        if (!Objects.equals(area.getAreaCode(), task.getServiceAreaCode())
                || !StringUtils.hasText(task.getServiceAreaHash())
                || !Objects.equals(area.getBoundaryHash(), task.getServiceAreaHash())) {
            throw new BusinessException(409, "上海市服务范围版本已变化，请重新提交任务");
        }

        List<BusiPrescriptionTaskField> fields = taskFieldMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTaskField>()
                        .eq(BusiPrescriptionTaskField::getTaskId, task.getId()));
        for (BusiPrescriptionTaskField field : fields) {
            if (requireRequestAuthorization) {
                authorization.requireFieldAccess(task.getFarmId(), field.getFieldId());
            }
            serviceArea.requireFieldWithin(field.getFieldId());
        }

        BusiAlgorithmModeEnum mode = BusiAlgorithmModeEnum.require(task.getAlgorithmMode());
        if (mode == BusiAlgorithmModeEnum.SATELLITE) {
            if (!StringUtils.hasText(task.getAoiGeojson())) {
                throw new BusinessException(422, "卫星处方必须选择田块或绘制 AOI");
            }
            requireWithin(task.getAoiGeojson());
        } else if (mode == BusiAlgorithmModeEnum.RGB || mode == BusiAlgorithmModeEnum.UAV_MULTISPECTRAL) {
            List<BusiPrescriptionTaskFile> files = taskFileMapper.selectList(
                    new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                            .eq(BusiPrescriptionTaskFile::getTaskId, task.getId())
                            .likeRight(BusiPrescriptionTaskFile::getFileRole, "image"));
            if (files.isEmpty()) throw new BusinessException(422, "处方任务缺少地理配准影像");
            boolean invalid = files.stream().anyMatch(f ->
                    !("WITHIN".equals(f.getScopeStatus()) || "CLIPPED".equals(f.getScopeStatus()))
                            || !StringUtils.hasText(f.getScopedStoragePath()));
            if (invalid) throw new BusinessException(422, "影像尚未通过上海市服务范围校验或显式裁剪");
        }
    }

    private void requireWithin(String geojson) {
        com.smartrice.gis.models.vo.SpatialScopeResultVO result = serviceArea.classify(geojson, false);
        if (result == null || !"WITHIN".equals(result.getClassification())) {
            throw new BusinessException(422, "任务 AOI 已不满足上海市服务范围");
        }
    }
}
