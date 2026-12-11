package com.smartrice.gis.algorithm.facade;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageActions;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import com.smartrice.gis.service.busi.BusiSatelliteSuccessAssembler;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.ToolEligibilityService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;

@Slf4j
@Component
public class SatelliteAlgorithmStrategy implements AlgorithmStrategy {

    @Resource
    private AlgorithmRedisMessageRouter messageRouter;

    @Resource
    private BusiPrescriptionTaskMapper taskMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource private SpatialServiceAreaService spatialServiceAreaService;
    @Resource private ToolEligibilityService toolEligibilityService;

    @Override
    public String supportedType() {
        return AlgorithmModeTypeMapper.TYPE_SATELLITE;
    }

    @Override
    public void start(BusiPrescriptionTask task) {
        if (!StringUtils.hasText(task.getAoiGeojson())) {
            throw new BusinessException(400, "卫星任务缺少 AOI GeoJSON");
        }
        String outputDir = resolveOutputDir(task.getId());
        Map<String, Object> payload = new HashMap<>();
        payload.put("algorithmMode", task.getAlgorithmMode());
        payload.put("aoiGeojson", task.getAoiGeojson());
        payload.put("outputDir", outputDir);
        if (StringUtils.hasText(task.getInputParams())) {
            payload.put("inputParams", task.getInputParams());
        }
        if (StringUtils.hasText(task.getSelectedSceneId())) {
            payload.put("preferredSceneId", task.getSelectedSceneId());
        }
        payload.put("serviceAreaScope", serviceAreaScopePayload(task));
        messageRouter.sendCommand(supportedType(), AlgorithmMessageActions.START, String.valueOf(task.getId()), payload);
        markRunning(task.getId());
    }

    @Override
    public void cancel(BusiPrescriptionTask task) {
        messageRouter.sendCommand(supportedType(), AlgorithmMessageActions.CANCEL, String.valueOf(task.getId()), Map.of());
    }

    @Override
    public void onEvent(AlgorithmMessageEnvelope envelope) {
        Long taskId = Long.valueOf(envelope.getPlatformTaskId());
        String action = envelope.getAction();
        if (shouldIgnoreLateEvent(taskId, action)) {
            log.info("ignore late satellite event action={} taskId={} (already terminal)", action, taskId);
            return;
        }
        BusiPrescriptionTask patch = new BusiPrescriptionTask();
        patch.setId(taskId);
        patch.setUpdateTime(new Date());
        if (AlgorithmMessageActions.PROGRESS.equals(action)) {
            patch.setStatus(BusiTaskStatusEnum.RUNNING.getCode());
            patch.setProgress(envelope.getProgress());
            patch.setProgressMessage(envelope.getMessage());
            taskMapper.updateById(patch);
            return;
        }
        if (AlgorithmMessageActions.SUCCEEDED.equals(action)) {
            toolEligibilityService.revalidateForResult(taskMapper.selectById(taskId));
            patch.setStatus(BusiTaskStatusEnum.SUCCESS.getCode());
            patch.setProgress(100);
            patch.setProgressMessage(envelope.getMessage() == null ? "完成" : envelope.getMessage());
            patch.setErrorMessage("");
            patch.setAnalyzeEndTime(new Date());
            if (StringUtils.hasText(envelope.getRunId())) {
                patch.setAlgorithmRunId(Long.valueOf(envelope.getRunId()));
            }
            if (StringUtils.hasText(envelope.getAlgorithmTaskId())) {
                patch.setAlgorithmTaskId(envelope.getAlgorithmTaskId());
            }
            applySucceededResult(patch, taskId, envelope.getPayload());
            taskMapper.updateById(patch);
            return;
        }
        if (AlgorithmMessageActions.FAILED.equals(action)) {
            patch.setStatus(BusiTaskStatusEnum.FAILED.getCode());
            patch.setErrorMessage(envelope.getMessage());
            patch.setProgressMessage(envelope.getMessage());
            patch.setAnalyzeEndTime(new Date());
            taskMapper.updateById(patch);
            return;
        }
        if (AlgorithmMessageActions.CANCELLED.equals(action)) {
            patch.setStatus(BusiTaskStatusEnum.CANCELLED.getCode());
            patch.setErrorMessage(envelope.getMessage());
            patch.setProgressMessage(envelope.getMessage());
            patch.setAnalyzeEndTime(new Date());
            taskMapper.updateById(patch);
            return;
        }
        throw new BusinessException(400, "unsupported action: " + action);
    }

    /**
     * 任务已终态（success/failed/cancelled）后，忽略晚到的 progress/succeeded。
     */
    private boolean shouldIgnoreLateEvent(Long taskId, String action) {
        if (!AlgorithmMessageActions.PROGRESS.equals(action)
                && !AlgorithmMessageActions.SUCCEEDED.equals(action)) {
            return false;
        }
        BusiPrescriptionTask current = taskMapper.selectById(taskId);
        if (current == null || current.getStatus() == null) {
            return false;
        }
        String status = current.getStatus();
        return BusiTaskStatusEnum.SUCCESS.getCode().equals(status)
                || BusiTaskStatusEnum.FAILED.getCode().equals(status)
                || BusiTaskStatusEnum.CANCELLED.getCode().equals(status);
    }

    private void markRunning(Long id) {
        BusiPrescriptionTask patch = new BusiPrescriptionTask();
        patch.setId(id);
        patch.setStatus(BusiTaskStatusEnum.RUNNING.getCode());
        patch.setProgress(0);
        patch.setProgressMessage("卫星处方任务已提交");
        patch.setErrorMessage("");
        patch.setAnalyzeStartTime(new Date());
        patch.setUpdateTime(new Date());
        taskMapper.updateById(patch);
    }

    @SuppressWarnings("unchecked")
    private void applySucceededResult(BusiPrescriptionTask patch, Long taskId, Map<String, Object> payload) {
        if (payload == null || payload.isEmpty()) {
            return;
        }
        Object resultObj = payload.get("result");
        if (!(resultObj instanceof Map<?, ?>)) {
            return;
        }
        Map<String, Object> result = (Map<String, Object>) resultObj;
        try {
            patch.setResultSummary(objectMapper.writeValueAsString(
                    BusiSatelliteSuccessAssembler.buildResultSummary(result)));
            patch.setResultJson(objectMapper.writeValueAsString(result));
            patch.setArtifactManifest(objectMapper.writeValueAsString(
                    BusiSatelliteSuccessAssembler.buildArtifactManifest(taskId, result)));
            Object mode = result.get("mode");
            if (mode != null && StringUtils.hasText(String.valueOf(mode))) {
                patch.setExecutionMode(String.valueOf(mode));
            }
            Object sceneMeta = result.get("scene_metadata");
            if (sceneMeta instanceof Map<?, ?> meta) {
                Object sceneId = meta.get("id");
                if (sceneId != null && StringUtils.hasText(String.valueOf(sceneId))) {
                    patch.setSelectedSceneId(String.valueOf(sceneId));
                }
            }
        } catch (Exception e) {
            log.warn("operation=SATELLITE_RESULT_PERSIST outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    private String resolveOutputDir(Long taskId) {
        Path dir = BusiPrescriptionArtifactPaths.outputDir(
                prescriptionAlgorithmConfig.getUploadTempDir(), taskId);
        try {
            Files.createDirectories(dir);
        } catch (Exception e) {
            throw new BusinessException(500, "创建任务输出目录失败: " + dir);
        }
        return dir.toAbsolutePath().normalize().toString();
    }

    private Map<String, Object> serviceAreaScopePayload(BusiPrescriptionTask task) {
        SpatialServiceAreaVO area = spatialServiceAreaService.requireAuthoritativeArea();
        Map<String, Object> scope = new HashMap<>();
        scope.put("serviceAreaCode", area.getAreaCode());
        scope.put("boundaryGeojson", parseBoundary(area.getBoundaryGeojson()));
        scope.put("boundaryVersion", task.getServiceAreaVersion());
        scope.put("boundaryHash", task.getServiceAreaHash());
        return scope;
    }

    private Object parseBoundary(String json) {
        try { return objectMapper.readValue(json, Object.class); }
        catch (Exception e) { throw new BusinessException(409, "上海市权威服务范围无效"); }
    }
}
