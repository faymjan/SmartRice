package com.smartrice.gis.service.busi.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.PrescriptionAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiArtifactStatusEnum;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.service.CogTransferTaskService;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactService;
import com.smartrice.gis.service.FarmScopeService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

@Slf4j
@Service
public class BusiPrescriptionArtifactServiceImpl implements BusiPrescriptionArtifactService {

    private static final String ZIP_KEY = "zip";
    private static final String UNRECOVERABLE_LOCAL_ZIP_REASON = "LOCAL_OBJECT_MISSING_SOURCE_UNAVAILABLE";

    @Resource
    private BusiPrescriptionTaskMapper taskMapper;

    @Resource
    private BusiPrescriptionTaskFileMapper fileMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource
    private CogTransferTaskService cogTransferTaskService;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    @Override
    public Map<String, Object> getInputPreview(Long taskId) {
        BusiPrescriptionTask task = requireUavSourceTask(taskId);
        if (!prescriptionAlgorithmConfig.isInputPreviewEnabled()) {
            throw new BusinessException(400, "输入影像预览未启用（input-preview-enabled=false）");
        }
        BusiPrescriptionTaskFile file = requireLatestImageFile(taskId);
        requireSourceImage(task, file);

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("inputFile", buildFileMeta(file));
        out.putAll(cogTransferTaskService.previewInfo(taskId));
        if ("success".equals(out.get("cogStatus"))) {
            if (PrescriptionAlgorithmModeEnum.UAV_MULTISPECTRAL.getCode().equals(task.getAlgorithmMode())) {
                requireBoundCog(task, file);
            }
            cogTransferTaskService.requireReadyCogFile(taskId);
        } else if (PrescriptionAlgorithmModeEnum.UAV_MULTISPECTRAL.getCode().equals(task.getAlgorithmMode())) {
            throw new BusinessException(404, "多光谱输入影像 COG 尚未就绪");
        }
        // 覆盖旧前缀，指向 busi COG 下载
        if (out.containsKey("cogUrl")) {
            out.put("cogUrl", "/business/busi/prescription-task/" + taskId + "/input/cog");
        }
        out.put("fileUrl", "/business/busi/prescription-task/" + taskId + "/input/file");
        return out;
    }

    @Override
    public Path requireInputFile(Long taskId) {
        BusiPrescriptionTask task = requireUavSourceTask(taskId);
        return requireSourceImage(task, requireLatestImageFile(taskId));
    }

    @Override
    public Path requireInputCogPath(Long taskId) {
        BusiPrescriptionTask task = requireUavSourceTask(taskId);
        BusiPrescriptionTaskFile file = requireLatestImageFile(taskId);
        requireSourceImage(task, file);
        if (PrescriptionAlgorithmModeEnum.UAV_MULTISPECTRAL.getCode().equals(task.getAlgorithmMode())) {
            requireBoundCog(task, file);
        }
        return cogTransferTaskService.requireReadyCogFile(taskId);
    }

    @Override
    public byte[] downloadTif(Long taskId) {
        requireSuccess(taskId);
        Path file = BusiPrescriptionArtifactPaths.resolveOutputFile(
                prescriptionAlgorithmConfig.getUploadTempDir(),
                taskId,
                BusiPrescriptionArtifactPaths.DEFAULT_TIF);
        return readBytes(BusiPrescriptionArtifactPaths.requireExistingFile(file, "处方 GeoTIFF"));
    }

    @Override
    public InputStream downloadZip(Long taskId) {
        requireSuccess(taskId);
        String objectKey = requireAvailableZipObjectKey(taskId);
        try {
            return rustFsObjectService.download(objectKey).join();
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.error("operation=ARTIFACT_ZIP_DOWNLOAD outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
            throw new BusinessException(502, "ZIP 下载失败，请稍后重试");
        }
    }

    @Override
    public byte[] downloadOverlay(Long taskId) {
        requireSuccess(taskId);
        Path file = BusiPrescriptionArtifactPaths.resolvePreviewOrOverlay(
                prescriptionAlgorithmConfig.getUploadTempDir(), taskId);
        return readBytes(BusiPrescriptionArtifactPaths.requireExistingFile(file, "处方预览图"));
    }

    @Override
    public byte[] downloadPdf(Long taskId) {
        requireSuccess(taskId);
        Path file = BusiPrescriptionArtifactPaths.resolveOutputFile(
                prescriptionAlgorithmConfig.getUploadTempDir(),
                taskId,
                BusiPrescriptionArtifactPaths.DEFAULT_PDF);
        return readBytes(BusiPrescriptionArtifactPaths.requireExistingFile(file, "分析报告 PDF"));
    }

    @Override
    public byte[] downloadArtifact(Long taskId, String artifactName) {
        requireSuccess(taskId);
        String safe = BusiPrescriptionArtifactPaths.sanitizeArtifactName(artifactName);
        Path file = BusiPrescriptionArtifactPaths.resolveOutputFile(
                prescriptionAlgorithmConfig.getUploadTempDir(), taskId, safe);
        return readBytes(BusiPrescriptionArtifactPaths.requireExistingFile(file, safe));
    }

    @Override
    public PresignedUrlResult getTifPresignedUrl(Long taskId) {
        // 本地盘主产物：无对象存储时返回空，前端走直下
        requireSuccess(taskId);
        throw new BusinessException(404, "处方 GeoTIFF 尚未归档到对象存储，请直接下载");
    }

    @Override
    public PresignedUrlResult getZipPresignedUrl(Long taskId) {
        requireSuccess(taskId);
        String objectKey = requireAvailableZipObjectKey(taskId);
        return rustFsObjectService.presignDownload(objectKey, null);
    }

    @Override
    public PresignedUrlResult getPreviewPresignedUrl(Long taskId) {
        requireSuccess(taskId);
        throw new BusinessException(404, "处方预览图尚未归档到对象存储，请直接下载");
    }

    @Override
    public Map<String, Object> renderTilesMeta(Long taskId) {
        BusiPrescriptionTask task = requireSuccess(taskId);
        String mode = task.getAlgorithmMode();
        if (PrescriptionAlgorithmModeEnum.RGB.getCode().equals(mode)
                || "satellite".equals(mode)) {
            throw new BusinessException(404, "请使用 WMS 图层查看处方（不支持本地瓦片回退）");
        }
        throw new BusinessException(404, "当前模式不支持本地瓦片渲染");
    }

    @Override
    public byte[] renderTile(Long taskId, int z, int x, int y) {
        BusiPrescriptionTask task = requireSuccess(taskId);
        String mode = task.getAlgorithmMode();
        if (PrescriptionAlgorithmModeEnum.RGB.getCode().equals(mode)
                || "satellite".equals(mode)) {
            throw new BusinessException(404, "请使用 WMS 图层查看处方（不支持本地瓦片回退）");
        }
        throw new BusinessException(404, "当前模式不支持本地瓦片渲染");
    }

    @Override
    public Map<String, Object> regenerateZip(Long taskId) {
        BusiPrescriptionTask task = requireSuccess(taskId);
        if (!PrescriptionAlgorithmModeEnum.RGB.getCode().equals(task.getAlgorithmMode())) {
            throw new BusinessException(400, "仅 RGB 模式支持 ZIP 重建");
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("prescription_task_id", String.valueOf(taskId));
        if (task.getAlgorithmRunId() != null) {
            body.put("run_id", String.valueOf(task.getAlgorithmRunId()));
        }
        try {
            Map<String, Object> resp = prescriptionRgbWebClient.post()
                    .uri("/packages/zip/regenerate")
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block(Duration.ofMillis(Math.max(10_000L, prescriptionAlgorithmConfig.getConnectTimeoutMs())));
            if (resp == null) {
                throw new BusinessException(502, "ZIP 重建请求失败");
            }
            Object code = resp.get("code");
            if (code != null && !"0".equals(String.valueOf(code)) && !"200".equals(String.valueOf(code))) {
                throw new BusinessException(502, String.valueOf(resp.getOrDefault("msg", "ZIP 重建请求失败")));
            }
            Object data = resp.get("data");
            if (data instanceof Map<?, ?> m) {
                @SuppressWarnings("unchecked")
                Map<String, Object> cast = (Map<String, Object>) m;
                return cast;
            }
            return Collections.emptyMap();
        } catch (BusinessException e) {
            throw e;
        } catch (WebClientResponseException e) {
            throw new BusinessException(502, "ZIP 重建请求失败");
        } catch (Exception e) {
            log.error("operation=ARTIFACT_ZIP_REBUILD outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
            throw new BusinessException(502, "ZIP 重建请求失败");
        }
    }

    private BusiPrescriptionTask requireUavSourceTask(Long taskId) {
        BusiPrescriptionTask task = requireTask(taskId);
        if (!UavSourcePreviewContract.supports(task.getAlgorithmMode())) {
            throw new BusinessException(400, "当前任务不支持无人机输入影像预览");
        }
        return task;
    }

    private BusiPrescriptionTask requireSuccess(Long taskId) {
        BusiPrescriptionTask task = requireTask(taskId);
        if (!BusiTaskStatusEnum.SUCCESS.getCode().equals(task.getStatus())) {
            throw new BusinessException(400, "任务尚未生成成功，暂不可下载产物");
        }
        return task;
    }

    private BusiPrescriptionTask requireTask(Long taskId) {
        if (taskId == null) {
            throw new BusinessException(400, "任务 ID 无效");
        }
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null || task.getFarmId() == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        farmScopeService.requireTaskAccess(taskId, task.getFarmId());
        return task;
    }

    private Map<String, Object> requireReadyZipNode(Long taskId) {
        BusiPrescriptionTask task = requireTask(taskId);
        Map<String, Object> root = readJsonMap(task.getZipPackage());
        Object zipObj = root.get(ZIP_KEY);
        if (!(zipObj instanceof Map<?, ?>)) {
            throw new BusinessException(404, "ZIP 尚未生成，请稍后重试");
        }
        @SuppressWarnings("unchecked")
        Map<String, Object> zip = (Map<String, Object>) zipObj;
        String status = firstNonBlank(asString(zip.get("status")), "");
        if (!BusiArtifactStatusEnum.READY.getCode().equals(status)) {
            if (BusiArtifactStatusEnum.PENDING.getCode().equals(status)
                    || BusiArtifactStatusEnum.RUNNING.getCode().equals(status)) {
                throw new BusinessException(404, "ZIP 正在生成中，请稍后重试");
            }
            if (BusiArtifactStatusEnum.FAILED.getCode().equals(status)) {
                String errorMessage = firstNonBlank(
                        asString(zip.get("errorMessage")),
                        asString(zip.get("error_message")));
                if (UNRECOVERABLE_LOCAL_ZIP_REASON.equals(errorMessage)) {
                    throw new BusinessException(410, "ZIP 产物不可用：历史源资产缺失");
                }
                throw new BusinessException(502, "ZIP 生成失败，请重建后再下载");
            }
            throw new BusinessException(404, "ZIP 尚未就绪");
        }
        return zip;
    }

    private String requireAvailableZipObjectKey(Long taskId) {
        Map<String, Object> zip = requireReadyZipNode(taskId);
        String objectKey = firstNonBlank(asString(zip.get("objectKey")), asString(zip.get("object_key")));
        if (!StringUtils.hasText(objectKey)) {
            throw new BusinessException(410, "ZIP 对象信息不完整，请重新生成");
        }
        Long declaredSize = asPositiveLong(zip.get("sizeBytes"), zip.get("size_bytes"));
        if (declaredSize == null) {
            throw new BusinessException(410, "ZIP 存储元数据不可用，请重新生成");
        }
        try {
            if (!Boolean.TRUE.equals(rustFsObjectService.exists(objectKey).join())) {
                throw new BusinessException(410, "ZIP 对象已不可用，请重新生成");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.error("operation=ARTIFACT_ZIP_EXISTS outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
            throw new BusinessException(503, "ZIP 存储暂不可用，请稍后重试");
        }
        return objectKey;
    }

    private static Long asPositiveLong(Object... values) {
        if (values == null) {
            return null;
        }
        for (Object value : values) {
            if (value == null) {
                continue;
            }
            try {
                long parsed = Long.parseLong(String.valueOf(value).trim());
                if (parsed > 0L) {
                    return parsed;
                }
            } catch (NumberFormatException ignored) {
                // Try the next compatible key.
            }
        }
        return null;
    }

    private BusiPrescriptionTaskFile requireLatestImageFile(Long taskId) {
        BusiPrescriptionTaskFile file = fileMapper.selectOne(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getFileRole, BusiFileRoleEnum.IMAGE.getCode())
                .orderByDesc(BusiPrescriptionTaskFile::getCreateTime)
                .last("LIMIT 1"));
        if (file == null) {
            throw new BusinessException(404, "输入影像尚未上传");
        }
        return file;
    }

    private Path requireLocalImage(BusiPrescriptionTaskFile file) {
        if (!StringUtils.hasText(file.getStoragePath())) {
            throw new BusinessException(404, "输入影像路径缺失");
        }
        Path path = Paths.get(file.getStoragePath()).toAbsolutePath().normalize();
        if (!Files.isRegularFile(path)) {
            throw new BusinessException(404, "输入影像文件不存在：" + path);
        }
        return path;
    }

    private Path requireCommittedImage(Long taskId, BusiPrescriptionTaskFile file) {
        Path path = requireLocalImage(file);
        UavSourcePreviewContract.requireCommittedImage(
                BusiPrescriptionArtifactPaths.mergedImagePath(prescriptionAlgorithmConfig.getUploadTempDir(), taskId),
                path, file.getFileSize());
        return path;
    }

    private Path requireSourceImage(BusiPrescriptionTask task, BusiPrescriptionTaskFile file) {
        // Legacy RGB records predate sourceFileId/fileRole COG registration and
        // can live outside the current upload root. Keep their established path.
        if (PrescriptionAlgorithmModeEnum.RGB.getCode().equals(task.getAlgorithmMode())) {
            return requireLocalImage(file);
        }
        return requireCommittedImage(task.getId(), file);
    }

    private void requireBoundCog(BusiPrescriptionTask task, BusiPrescriptionTaskFile file) {
        Map<String, Object> cog = readJsonMap(task.getCogTransfer());
        UavSourcePreviewContract.requireBoundCog(cog, file.getId(), file.getStoragePath());
    }

    private Map<String, Object> buildFileMeta(BusiPrescriptionTaskFile file) {
        Map<String, Object> meta = new LinkedHashMap<>();
        meta.put("fileName", file.getOriginalName());
        meta.put("fileSize", file.getFileSize());
        meta.put("mimeType", file.getMimeType());
        meta.put("storageType", "local");
        meta.put("uploadedAt", file.getUpdateTime() != null
                ? file.getUpdateTime().toInstant().toString() : null);
        return meta;
    }

    private byte[] readBytes(Path file) {
        try {
            return Files.readAllBytes(file);
        } catch (Exception e) {
            throw new BusinessException(500, "读取产物失败：" + e.getMessage());
        }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> readJsonMap(String raw) {
        if (!StringUtils.hasText(raw)) {
            return Collections.emptyMap();
        }
        try {
            Object parsed = objectMapper.readValue(raw, Object.class);
            if (parsed instanceof Map<?, ?> map) {
                return (Map<String, Object>) map;
            }
            return Collections.emptyMap();
        } catch (Exception e) {
            return Collections.emptyMap();
        }
    }

    private static String asString(Object v) {
        return v == null ? null : String.valueOf(v).trim();
    }

    private static String firstNonBlank(String... values) {
        if (values == null) {
            return null;
        }
        for (String v : values) {
            if (StringUtils.hasText(v)) {
                return v;
            }
        }
        return null;
    }
}
