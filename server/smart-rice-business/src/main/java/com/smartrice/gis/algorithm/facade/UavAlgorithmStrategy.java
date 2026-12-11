package com.smartrice.gis.algorithm.facade;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageActions;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.ToolEligibilityService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.busi.BusiUavSuccessAssembler;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Date;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Slf4j
@Component
public class UavAlgorithmStrategy implements AlgorithmStrategy {
    @Resource private SpatialServiceAreaService spatialServiceAreaService;
    @Resource private ToolEligibilityService toolEligibilityService;

    private static final String UPLOAD_MODE_MULTI = "multi_band";
    private static final String UPLOAD_MODE_SINGLE = "single_band";
    private static final List<String> REQUIRED_BAND_ROLES = List.of(
            BusiFileRoleEnum.IMAGE_R.getCode(),
            BusiFileRoleEnum.IMAGE_G.getCode(),
            BusiFileRoleEnum.IMAGE_RE.getCode(),
            BusiFileRoleEnum.IMAGE_NIR.getCode());

    @Resource
    private AlgorithmRedisMessageRouter messageRouter;

    @Resource
    private BusiPrescriptionTaskMapper taskMapper;

    @Resource
    private BusiPrescriptionTaskFileMapper fileMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Override
    public String supportedType() {
        return AlgorithmModeTypeMapper.TYPE_UAV;
    }

    @Override
    public void start(BusiPrescriptionTask task) {
        Map<String, Object> inputParams = parseInputParams(task.getInputParams());
        String uploadMode = resolveUploadMode(inputParams);
        String outputDir = resolveOutputDir(task.getId());

        Map<String, Object> payload = new HashMap<>();
        payload.put("outputDir", outputDir);
        payload.put("algorithmMode", task.getAlgorithmMode());
        payload.put("uploadMode", uploadMode);
        if (!inputParams.isEmpty()) {
            payload.put("inputParams", task.getInputParams());
        }
        payload.put("serviceAreaScope", serviceAreaScopePayload(task));

        if (UPLOAD_MODE_SINGLE.equals(uploadMode)) {
            payload.put("bandPaths", resolveBandPaths(task.getId()));
        } else {
            String imagePath = resolveFilePath(task.getId(), BusiFileRoleEnum.IMAGE.getCode());
            if (!StringUtils.hasText(imagePath)) {
                throw new BusinessException(400, "UAV multi_band 任务缺少主影像文件");
            }
            payload.put("imagePath", imagePath);
        }

        messageRouter.sendCommand(
                supportedType(),
                AlgorithmMessageActions.START,
                String.valueOf(task.getId()),
                payload);

        BusiPrescriptionTask patch = new BusiPrescriptionTask();
        patch.setId(task.getId());
        patch.setStatus(BusiTaskStatusEnum.RUNNING.getCode());
        patch.setProgress(0);
        patch.setProgressMessage("UAV 处方任务已提交算法服务");
        patch.setErrorMessage("");
        patch.setAnalyzeStartTime(new Date());
        patch.setUpdateTime(new Date());
        taskMapper.updateById(patch);
    }

    @Override
    public void cancel(BusiPrescriptionTask task) {
        messageRouter.sendCommand(
                supportedType(),
                AlgorithmMessageActions.CANCEL,
                String.valueOf(task.getId()),
                Map.of());
    }

    @Override
    public void onEvent(AlgorithmMessageEnvelope envelope) {
        Long taskId = Long.valueOf(envelope.getPlatformTaskId());
        String action = envelope.getAction();
        if (shouldIgnoreLateEvent(taskId, action)) {
            log.info("ignore late uav event action={} taskId={} (already terminal)", action, taskId);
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
        }
    }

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
                    BusiUavSuccessAssembler.buildResultSummary(result)));
            patch.setResultJson(objectMapper.writeValueAsString(result));
            patch.setArtifactManifest(objectMapper.writeValueAsString(
                    BusiUavSuccessAssembler.buildArtifactManifest(taskId, result)));
            Object mode = result.get("mode");
            if (mode != null && StringUtils.hasText(String.valueOf(mode))) {
                patch.setExecutionMode(String.valueOf(mode));
            }
        } catch (Exception e) {
            log.warn("operation=UAV_RESULT_PERSIST outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    private Map<String, String> resolveBandPaths(Long taskId) {
        Map<String, String> paths = new LinkedHashMap<>();
        for (String role : REQUIRED_BAND_ROLES) {
            String path = resolveFilePath(taskId, role);
            if (!StringUtils.hasText(path)) {
                throw new BusinessException(400, "UAV single_band 缺少波段文件: " + role);
            }
            paths.put(role, path);
        }
        String optionalB = resolveFilePath(taskId, BusiFileRoleEnum.IMAGE_B.getCode());
        if (StringUtils.hasText(optionalB)) {
            paths.put(BusiFileRoleEnum.IMAGE_B.getCode(), optionalB);
        }
        return paths;
    }

    private String resolveFilePath(Long taskId, String fileRole) {
        BusiPrescriptionTaskFile file = fileMapper.selectOne(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getFileRole, fileRole)
                .last("LIMIT 1"));
        return file == null ? null : file.getScopedStoragePath();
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

    private Map<String, Object> parseInputParams(String json) {
        if (!StringUtils.hasText(json)) {
            return Map.of();
        }
        try {
            Map<String, Object> parsed = objectMapper.readValue(json, new TypeReference<>() {
            });
            return parsed == null ? Map.of() : parsed;
        } catch (Exception e) {
            return Map.of();
        }
    }

    private String resolveUploadMode(Map<String, Object> inputParams) {
        Object mode = inputParams.get("uploadMode");
        if (mode == null) {
            mode = inputParams.get("upload_mode");
        }
        if (mode != null && StringUtils.hasText(String.valueOf(mode))) {
            String normalized = String.valueOf(mode).trim().toLowerCase();
            if (UPLOAD_MODE_SINGLE.equals(normalized)) {
                return UPLOAD_MODE_SINGLE;
            }
        }
        return UPLOAD_MODE_MULTI;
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
