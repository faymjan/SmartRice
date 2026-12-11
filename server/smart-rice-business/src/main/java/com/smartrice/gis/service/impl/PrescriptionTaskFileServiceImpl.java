package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.PrescriptionAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.service.PrescriptionTaskFileService;
import com.smartrice.gis.service.RustFsObjectService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * RGB 主影像台账：读写 {@code busi_prescription_task_file}（方案① cutover）。
 */
@Slf4j
@Service
public class PrescriptionTaskFileServiceImpl implements PrescriptionTaskFileService {

    private static final String MINIO_KEY_PREFIX = "prescription/";

    @Resource
    private BusiPrescriptionTaskFileMapper busiPrescriptionTaskFileMapper;

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long saveTaskImageFromChunks(Long taskId, Path mergedPath, String originalName, long fileSize) {
        if (taskId == null) {
            throw new BusinessException(400, "任务 ID 无效");
        }
        if (mergedPath == null || !Files.isRegularFile(mergedPath)) {
            throw new BusinessException(400, "合并后影像文件不存在");
        }
        BusiPrescriptionTask task = busiPrescriptionTaskMapper.selectById(taskId);
        if (task == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        if (!PrescriptionAlgorithmModeEnum.RGB.getCode().equals(task.getAlgorithmMode())) {
            throw new BusinessException(400, "当前任务不是 RGB 模式");
        }

        String resolvedName = StringUtils.hasText(originalName) ? originalName : "image.tif";
        String lowerName = resolvedName.toLowerCase(Locale.ROOT);
        if (!lowerName.endsWith(".tif") && !lowerName.endsWith(".tiff")) {
            throw new BusinessException(400, "RGB 主影像仅支持 TIFF 格式");
        }

        busiPrescriptionTaskFileMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getFileRole, BusiFileRoleEnum.IMAGE.getCode()));

        BusiPrescriptionTaskFile entity = new BusiPrescriptionTaskFile();
        entity.setId(IdWorker.getId());
        entity.setTaskId(taskId);
        entity.setFileRole(BusiFileRoleEnum.IMAGE.getCode());
        entity.setOriginalName(resolvedName);
        entity.setStoragePath(mergedPath.toString());
        entity.setFileSize(fileSize);
        entity.setMimeType("image/tiff");
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        busiPrescriptionTaskFileMapper.insert(entity);
        return entity.getId();
    }

    @Override
    public Path requireImagePath(Long taskId) {
        BusiPrescriptionTaskFile latest = requireLatestImageFile(taskId);
        if (isMinioObjectKey(latest.getStoragePath())) {
            throw new BusinessException(400, "影像已存储于对象存储，请重新分片上传");
        }
        Path path = Paths.get(latest.getStoragePath());
        if (!Files.isRegularFile(path)) {
            throw new BusinessException(400, "上传影像不存在，请重新上传");
        }
        return path;
    }

    @Override
    public boolean hasInputImage(Long taskId) {
        if (taskId == null) {
            return false;
        }
        BusiPrescriptionTaskFile latest = busiPrescriptionTaskFileMapper.selectOne(
                new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                        .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                        .eq(BusiPrescriptionTaskFile::getFileRole, BusiFileRoleEnum.IMAGE.getCode())
                        .orderByDesc(BusiPrescriptionTaskFile::getCreateTime)
                        .last("LIMIT 1"));
        return latest != null && StringUtils.hasText(latest.getStoragePath());
    }

    private BusiPrescriptionTaskFile requireLatestImageFile(Long taskId) {
        BusiPrescriptionTaskFile latest = busiPrescriptionTaskFileMapper.selectOne(
                new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                        .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                        .eq(BusiPrescriptionTaskFile::getFileRole, BusiFileRoleEnum.IMAGE.getCode())
                        .orderByDesc(BusiPrescriptionTaskFile::getCreateTime)
                        .last("LIMIT 1"));
        if (latest == null || !StringUtils.hasText(latest.getStoragePath())) {
            throw new BusinessException(400, "请先上传 RGB 主影像");
        }
        return latest;
    }

    private boolean isMinioObjectKey(String storagePath) {
        return StringUtils.hasText(storagePath) && storagePath.startsWith(MINIO_KEY_PREFIX);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void deleteByTaskId(Long taskId) {
        if (taskId == null) {
            return;
        }
        List<BusiPrescriptionTaskFile> files = busiPrescriptionTaskFileMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                        .eq(BusiPrescriptionTaskFile::getTaskId, taskId));
        for (BusiPrescriptionTaskFile file : files) {
            deleteStorageBestEffort(taskId, file == null ? null : file.getStoragePath());
        }
        busiPrescriptionTaskFileMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId));
        deleteLocalTaskUploadDir(taskId);
    }

    /** 本地路径或历史对象 key；失败只记日志，不阻断删库。 */
    private void deleteStorageBestEffort(Long taskId, String storagePath) {
        if (!StringUtils.hasText(storagePath)) {
            return;
        }
        String path = storagePath.trim();
        if (isMinioObjectKey(path)) {
            try {
                rustFsObjectService.delete(path).join();
                log.info("operation=PRESCRIPTION_SOURCE_OBJECT_DELETE outcome=SUCCEEDED taskId={}", taskId);
            } catch (Exception e) {
                log.warn("operation=PRESCRIPTION_SOURCE_OBJECT_DELETE outcome=FAILED taskId={} errorClass={}",
                        taskId, e.getClass().getSimpleName());
            }
            return;
        }
        try {
            Path local = Paths.get(path);
            if (Files.isRegularFile(local)) {
                Files.deleteIfExists(local);
                log.info("operation=PRESCRIPTION_SOURCE_FILE_DELETE outcome=SUCCEEDED taskId={}", taskId);
            }
        } catch (Exception e) {
            log.warn("operation=PRESCRIPTION_SOURCE_FILE_DELETE outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    private void deleteLocalTaskUploadDir(Long taskId) {
        Path imagePath = Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize().resolve(String.valueOf(taskId));
        try {
            if (Files.isDirectory(imagePath)) {
                Files.walk(imagePath)
                        .sorted((a, b) -> b.compareTo(a))
                        .forEach(path -> {
                            try {
                                Files.deleteIfExists(path);
                            } catch (IOException ignored) {
                            }
                        });
            }
        } catch (IOException e) {
            log.warn("operation=PRESCRIPTION_UPLOAD_TEMP_CLEANUP outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }
}
