package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskFileBO;
import com.smartrice.gis.models.bo.prescription.PrescriptionChunkInitBO;
import com.smartrice.gis.models.domain.PrescriptionChunkUploadSession;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.models.enums.PrescriptionTaskStatusEnum;
import com.smartrice.gis.models.vo.PrescriptionChunkCompleteVO;
import com.smartrice.gis.models.vo.PrescriptionChunkInitVO;
import com.smartrice.gis.models.vo.PrescriptionChunkStatusVO;
import com.smartrice.gis.service.CogTransferTaskService;
import com.smartrice.gis.service.PrescriptionChunkUploadService;
import com.smartrice.gis.service.busi.BusiPrescriptionTaskService;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.RasterScopeService;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.util.StringUtils;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

/**
 * RGB/M3M 共用分片上传实现：分片落 {@code uploadTempDir/{taskId}/chunks/}，
 * complete 时校验并顺序合并为 image.tif，落 busi_prescription_task_file。
 */
@Slf4j
@Service
public class PrescriptionChunkUploadServiceImpl implements PrescriptionChunkUploadService {

    private static final int MIN_PART_SIZE = 5 * 1024 * 1024;
    private static final int MAX_PART_SIZE = 64 * 1024 * 1024;
    private static final int MAX_PART_COUNT = 10_000;
    private static final DateTimeFormatter ISO_OFFSET = DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private BusiPrescriptionTaskFileMapper busiPrescriptionTaskFileMapper;

    @Resource
    private BusiPrescriptionTaskService busiPrescriptionTaskService;

    @Resource
    private CogTransferTaskService cogTransferTaskService;

    @Resource
    private PrescriptionChunkUploadSessionStore sessionStore;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource private FarmScopeService farmScopeService;
    @Resource private RasterScopeService rasterScopeService;

    /** 上传临时目录（启动时解析为绝对路径并预创建，避免相对路径依赖 CWD 漂移） */
    private Path resolvedUploadTempDir;

    @PostConstruct
    public void initStorageDir() {
        this.resolvedUploadTempDir = Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize();
        try {
            Files.createDirectories(resolvedUploadTempDir);
            log.info("operation=CHUNK_UPLOAD_ROOT outcome=READY 本地分片存储根目录已就绪");
        } catch (IOException e) {
            log.error("operation=UPLOAD_TEMP_ROOT_CREATE outcome=FAILED errorClass={}",
                    e.getClass().getSimpleName());
            throw new IllegalStateException(
                    "上传临时目录不可用：" + resolvedUploadTempDir
                            + "，请检查配置 rice-algorithms.prescription.upload-temp-dir", e);
        }
    }

    private static final String DEFAULT_FILE_ROLE = "image";

    @Override
    public PrescriptionChunkInitVO initUpload(Long taskId, PrescriptionChunkInitBO bo) {
        ResolvedUploadTask task = requireChunkUploadableTask(taskId);
        validateTiffName(bo.getOriginalName());
        String fileRole = resolveFileRole(bo.getFileRole());
        long fileSize = bo.getFileSize();
        long maxUploadBytes = prescriptionAlgorithmConfig.getUploadMaxBytes();
        if (fileSize <= 0 || fileSize > maxUploadBytes) {
            throw new BusinessException(400, "文件大小超过上限（" + formatSizeLabel(maxUploadBytes) + "）");
        }

        int partSize = resolvePartSize(bo.getPartSize());
        int partCount = (int) Math.ceil((double) fileSize / partSize);
        if (partCount > MAX_PART_COUNT) {
            throw new BusinessException(400, "分片数量超过上限，请增大 partSize");
        }

        abortActiveUploadIfPresent(taskId, fileRole);

        Long uploadSessionId = IdWorker.getId();
        long sessionTtlSeconds = prescriptionAlgorithmConfig.getChunkSessionTtlHours() * 3600L;
        Instant expireAt = Instant.now().plusSeconds(sessionTtlSeconds);

        PrescriptionChunkUploadSession session = PrescriptionChunkUploadSession.builder()
                .uploadSessionId(uploadSessionId)
                .taskId(taskId)
                .originalName(bo.getOriginalName())
                .fileSize(fileSize)
                .partSize(partSize)
                .partCount(partCount)
                .contentType(StringUtils.hasText(bo.getContentType()) ? bo.getContentType() : "image/tiff")
                .status(PrescriptionChunkUploadSessionStore.initiatedStatus())
                .expireAt(ISO_OFFSET.format(expireAt.atZone(ZoneId.systemDefault())))
                .fileRole(fileRole)
                .build();
        sessionStore.save(session, sessionTtlSeconds);

        log.info("operation=CHUNK_INIT algorithmKey={} algorithm={} taskId={} fileRole={} uploadSessionId={} partCount={} partSize={}",
                task.algorithmMode(), algorithmLogLabel(task.algorithmMode()), taskId, fileRole,
                uploadSessionId, partCount, partSize);

        return PrescriptionChunkInitVO.builder()
                .uploadSessionId(uploadSessionId)
                .taskId(taskId)
                .partSize(partSize)
                .partCount(partCount)
                .maxUploadBytes(maxUploadBytes)
                .expireAt(session.getExpireAt())
                .expireInSeconds(sessionTtlSeconds)
                .build();
    }

    @Override
    public void uploadChunk(Long taskId, String uploadSessionIdText, int chunkIndex, MultipartFile file) {
        ResolvedUploadTask task = requireChunkUploadableTask(taskId);
        Long uploadSessionId = parseUploadSessionId(uploadSessionIdText);
        PrescriptionChunkUploadSession session = sessionStore.requireSession(uploadSessionId);
        assertSessionTask(session, taskId);
        if (!PrescriptionChunkUploadSessionStore.isActive(session.getStatus())) {
            throw new BusinessException(400, "上传会话已结束");
        }
        if (chunkIndex < 1 || chunkIndex > session.getPartCount()) {
            throw new BusinessException(400, "分片序号无效：" + chunkIndex);
        }
        if (file == null || file.isEmpty()) {
            throw new BusinessException(400, "分片内容为空");
        }

        Path chunkPath = chunksDir(taskId, session.getFileRole()).resolve(chunkIndex + ".part");
        try {
            ensureDirectory(chunkPath.getParent());
            file.transferTo(chunkPath.toFile());
        } catch (IOException e) {
            log.error("operation=UPLOAD_CHUNK_SAVE outcome=FAILED taskId={} session={} chunk={} errorClass={}",
                    taskId, uploadSessionId, chunkIndex, e.getClass().getSimpleName());
            throw new BusinessException(500, "保存分片失败");
        }

        if (PrescriptionChunkUploadSessionStore.initiatedStatus().equals(session.getStatus())) {
            long ttlSeconds = prescriptionAlgorithmConfig.getChunkSessionTtlHours() * 3600L;
            sessionStore.updateStatus(session, PrescriptionChunkUploadSessionStore.uploadingStatus(), ttlSeconds);
        }
        log.debug("operation=CHUNK_UPLOAD algorithmKey={} algorithm={} taskId={} fileRole={} chunk={} chunkTotal={} uploadSessionId={}",
                task.algorithmMode(), algorithmLogLabel(task.algorithmMode()), taskId,
                resolveFileRole(session.getFileRole()), chunkIndex, session.getPartCount(), uploadSessionId);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public PrescriptionChunkCompleteVO completeUpload(Long taskId, String uploadSessionIdText) {
        ResolvedUploadTask task = requireChunkUploadableTask(taskId);
        Long uploadSessionId = parseUploadSessionId(uploadSessionIdText);
        PrescriptionChunkUploadSession session = sessionStore.requireSession(uploadSessionId);
        assertSessionTask(session, taskId);
        if (!PrescriptionChunkUploadSessionStore.isActive(session.getStatus())) {
            throw new BusinessException(400, "上传会话已结束");
        }

        String fileRole = resolveFileRole(session.getFileRole());
        Path chunkDir = chunksDir(taskId, fileRole);
        Path mergedPath = mergedPathForRole(taskId, fileRole);
        try {
            ensureDirectory(mergedPath.getParent());
            try (FileChannel out = FileChannel.open(mergedPath,
                    StandardOpenOption.CREATE, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
                for (int partNumber = 1; partNumber <= session.getPartCount(); partNumber++) {
                    Path part = chunkDir.resolve(partNumber + ".part");
                    if (!Files.isRegularFile(part)) {
                        throw new BusinessException(400, "缺少分片 " + partNumber + "/" + session.getPartCount());
                    }
                    long expectedSize = expectedPartSize(session, partNumber);
                    long actualSize = Files.size(part);
                    if (actualSize != expectedSize) {
                        throw new BusinessException(400, "分片 " + partNumber + " 大小不一致（期望 "
                                + expectedSize + "，实际 " + actualSize + "）");
                    }
                    try (FileChannel in = FileChannel.open(part, StandardOpenOption.READ)) {
                        long transferred = in.transferTo(0, actualSize, out);
                        if (transferred != actualSize) {
                            throw new BusinessException(500, "分片 " + partNumber + " 合并失败");
                        }
                    }
                }
            }
            long mergedSize = Files.size(mergedPath);
            if (mergedSize != session.getFileSize()) {
                throw new BusinessException(400, "合并后文件大小与声明不一致");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (IOException | UncheckedIOException e) {
            log.error("operation=UPLOAD_CHUNK_MERGE outcome=FAILED taskId={} session={} errorClass={}",
                    taskId, uploadSessionId, e.getClass().getSimpleName());
            throw new BusinessException(500, "分片合并失败");
        }

        Long fileId = saveBusiTaskFileFromChunks(
                taskId, mergedPath, session.getOriginalName(), session.getFileSize(), fileRole);
        BusiPrescriptionTaskFile scopedFile = rasterScopeService.inspectAndClassify(taskId, fileId);
        if (BusiFileRoleEnum.IMAGE.getCode().equals(fileRole)) {
            if (TransactionSynchronizationManager.isActualTransactionActive() &&
                    TransactionSynchronizationManager.isSynchronizationActive()) {
                TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                    @Override public void afterCommit() { enqueueCommittedCog(taskId); }
                });
            } else {
                enqueueCommittedCog(taskId);
            }
        }

        deleteChunksDir(taskId, fileRole);

        long ttlSeconds = prescriptionAlgorithmConfig.getChunkSessionTtlHours() * 3600L;
        sessionStore.updateStatus(session, PrescriptionChunkUploadSessionStore.completedStatus(), ttlSeconds);

        String uploadedAt = ISO_OFFSET.format(Instant.now().atZone(ZoneId.systemDefault()));
        log.info("operation=CHUNK_COMPLETE algorithmKey={} algorithm={} taskId={} uploadSessionId={} fileRole={} fileId={} size={}",
                task.algorithmMode(), algorithmLogLabel(task.algorithmMode()), taskId,
                uploadSessionId, fileRole, fileId, session.getFileSize());

        return PrescriptionChunkCompleteVO.builder()
                .fileId(fileId)
                .taskId(taskId)
                .fileSize(session.getFileSize())
                .originalName(session.getOriginalName())
                .uploadedAt(uploadedAt)
                .scopeStatus(scopedFile.getScopeStatus())
                .scopeReason(scopedFile.getScopeReason())
                .build();
    }

    @Override
    public PrescriptionChunkStatusVO getUploadStatus(Long taskId, String uploadSessionIdText) {
        requireUploadableTask(taskId);
        PrescriptionChunkUploadSession session;
        if (StringUtils.hasText(uploadSessionIdText)) {
            session = sessionStore.requireSession(parseUploadSessionId(uploadSessionIdText));
            assertSessionTask(session, taskId);
        } else {
            session = sessionStore.findActiveByTaskId(taskId);
            if (session == null) {
                return null;
            }
        }
        String fileRole = resolveFileRole(session.getFileRole());
        return PrescriptionChunkStatusVO.builder()
                .uploadSessionId(session.getUploadSessionId())
                .taskId(session.getTaskId())
                .status(session.getStatus())
                .partCount(session.getPartCount())
                .partSize(session.getPartSize())
                .fileSize(session.getFileSize())
                .originalName(session.getOriginalName())
                .expireAt(session.getExpireAt())
                .uploadedChunkNumbers(listUploadedChunkNumbers(taskId, session.getPartCount(), fileRole))
                .build();
    }

    @Override
    public void abortUpload(Long taskId, String uploadSessionIdText) {
        requireChunkUploadableTask(taskId);
        Long uploadSessionId = parseUploadSessionId(uploadSessionIdText);
        PrescriptionChunkUploadSession session = sessionStore.requireSession(uploadSessionId);
        assertSessionTask(session, taskId);
        if (!PrescriptionChunkUploadSessionStore.isActive(session.getStatus())) {
            return;
        }
        deleteChunksDir(taskId, resolveFileRole(session.getFileRole()));
        long ttlSeconds = prescriptionAlgorithmConfig.getChunkSessionTtlHours() * 3600L;
        sessionStore.updateStatus(session, PrescriptionChunkUploadSessionStore.abortedStatus(), ttlSeconds);
        log.info("chunk aborted taskId={} session={}", taskId, uploadSessionId);
    }

    @Override
    public void abortActiveUploadIfPresent(Long taskId) {
        abortActiveUploadIfPresent(taskId, DEFAULT_FILE_ROLE);
    }

    private void abortActiveUploadIfPresent(Long taskId, String fileRole) {
        if (taskId == null) {
            return;
        }
        PrescriptionChunkUploadSession active = sessionStore.findActiveByTaskId(taskId, resolveFileRole(fileRole));
        if (active == null) {
            return;
        }
        deleteChunksDir(taskId, resolveFileRole(active.getFileRole()));
        long ttlSeconds = prescriptionAlgorithmConfig.getChunkSessionTtlHours() * 3600L;
        sessionStore.updateStatus(active, PrescriptionChunkUploadSessionStore.abortedStatus(), ttlSeconds);
    }

    private List<Integer> listUploadedChunkNumbers(Long taskId, int partCount, String fileRole) {
        List<Integer> numbers = new ArrayList<>();
        Path dir = chunksDir(taskId, fileRole);
        if (!Files.isDirectory(dir)) {
            return numbers;
        }
        try (Stream<Path> paths = Files.list(dir)) {
            paths.filter(Files::isRegularFile)
                    .map(p -> p.getFileName().toString())
                    .filter(name -> name.endsWith(".part"))
                    .forEach(name -> {
                        String base = name.substring(0, name.length() - ".part".length());
                        try {
                            int idx = Integer.parseInt(base);
                            if (idx >= 1 && idx <= partCount) {
                                numbers.add(idx);
                            }
                        } catch (NumberFormatException ignored) {
                        }
                    });
        } catch (IOException e) {
            log.warn("operation=UPLOAD_CHUNK_LIST outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
        numbers.sort(Comparator.naturalOrder());
        return numbers;
    }

    private void deleteChunksDir(Long taskId, String fileRole) {
        Path dir = chunksDir(taskId, fileRole);
        if (!Files.isDirectory(dir)) {
            return;
        }
        try (Stream<Path> paths = Files.walk(dir)) {
            paths.sorted(Comparator.reverseOrder()).forEach(path -> {
                try {
                    Files.deleteIfExists(path);
                } catch (IOException ignored) {
                }
            });
        } catch (IOException e) {
            log.warn("operation=UPLOAD_CHUNK_CLEANUP outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    private Path chunksDir(Long taskId, String fileRole) {
        return resolvedUploadTempDir.resolve(String.valueOf(taskId))
                .resolve("chunks")
                .resolve(resolveFileRole(fileRole));
    }

    private Path mergedPathForRole(Long taskId, String fileRole) {
        String role = resolveFileRole(fileRole);
        if (BusiFileRoleEnum.IMAGE.getCode().equals(role)) {
            return BusiPrescriptionArtifactPaths.mergedImagePath(
                    resolvedUploadTempDir.toString(), taskId);
        }
        return BusiPrescriptionArtifactPaths.inputBandPath(
                resolvedUploadTempDir.toString(), taskId, role);
    }

    private Long saveBusiTaskFileFromChunks(
            Long taskId, Path mergedPath, String originalName, long fileSize, String fileRole) {
        String role = resolveFileRole(fileRole);
        BusiFileRoleEnum roleEnum = BusiFileRoleEnum.require(role);
        busiPrescriptionTaskFileMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getFileRole, roleEnum.getCode()));
        BusiPrescriptionTaskFileBO bo = new BusiPrescriptionTaskFileBO();
        bo.setFileRole(roleEnum.getCode());
        bo.setOriginalName(StringUtils.hasText(originalName) ? originalName : role + ".tif");
        bo.setStoragePath(mergedPath.toAbsolutePath().normalize().toString());
        bo.setFileSize(fileSize);
        bo.setMimeType("image/tiff");
        return busiPrescriptionTaskService.addFile(taskId, bo);
    }

    private ResolvedUploadTask requireChunkUploadableTask(Long taskId) {
        ResolvedUploadTask task = requireUploadableTask(taskId);
        if (!PrescriptionTaskStatusEnum.isEditable(task.status())) {
            throw new BusinessException(400, "当前任务状态不允许上传影像");
        }
        return task;
    }

    private ResolvedUploadTask requireUploadableTask(Long taskId) {
        if (taskId == null) {
            throw new BusinessException(400, "任务 ID 无效");
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(taskId);
        if (busi == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        farmScopeService.requireTaskAccess(taskId, busi.getFarmId());
        String mode = busi.getAlgorithmMode();
        if (!BusiAlgorithmModeEnum.RGB.getCode().equals(mode)
                && !BusiAlgorithmModeEnum.UAV_MULTISPECTRAL.getCode().equals(mode)) {
            throw new BusinessException(400, "当前任务不支持分片上传");
        }
        return new ResolvedUploadTask(taskId, busi.getStatus(), mode);
    }

    private static String resolveFileRole(String fileRole) {
        if (!StringUtils.hasText(fileRole)) {
            return DEFAULT_FILE_ROLE;
        }
        return BusiFileRoleEnum.require(fileRole.trim()).getCode();
    }

    private record ResolvedUploadTask(Long id, String status, String algorithmMode) {
    }

    private void enqueueCommittedCog(Long taskId) {
        try {
            cogTransferTaskService.enqueue(taskId);
        } catch (Exception e) {
            log.warn("operation=ENSURE_COG caller=CHUNK_COMPLETE outcome=DEFERRED_TO_SCHEDULER taskId={} fileRole=image cogPurpose=INPUT_COG errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    private static String algorithmLogLabel(String algorithmMode) {
        return switch (BusiAlgorithmModeEnum.require(algorithmMode)) {
            case RGB -> "RGB";
            case UAV_MULTISPECTRAL -> "M3M";
            default -> throw new IllegalArgumentException("chunk upload algorithm is not supported: " + algorithmMode);
        };
    }

    private long expectedPartSize(PrescriptionChunkUploadSession session, int partNumber) {
        if (partNumber < session.getPartCount()) {
            return session.getPartSize();
        }
        long rest = session.getFileSize() - (long) (session.getPartCount() - 1) * session.getPartSize();
        return rest > 0 ? rest : session.getPartSize();
    }

    /** 目录不存在则创建（幂等），供分片/合并写入前调用 */
    private void ensureDirectory(Path dir) throws IOException {
        if (dir != null && !Files.isDirectory(dir)) {
            Files.createDirectories(dir);
        }
    }

    private void assertSessionTask(PrescriptionChunkUploadSession session, Long taskId) {
        if (session.getTaskId() == null || !session.getTaskId().equals(taskId)) {
            throw new BusinessException(400, "上传会话与任务不匹配");
        }
    }

    private Long parseUploadSessionId(String uploadSessionId) {
        if (!StringUtils.hasText(uploadSessionId)) {
            throw new BusinessException(400, "uploadSessionId 无效");
        }
        try {
            return Long.valueOf(uploadSessionId.trim());
        } catch (NumberFormatException e) {
            throw new BusinessException(400, "uploadSessionId 无效");
        }
    }

    private void validateTiffName(String originalName) {
        if (!StringUtils.hasText(originalName)) {
            throw new BusinessException(400, "原始文件名不能为空");
        }
        String lower = originalName.toLowerCase(Locale.ROOT);
        if (!lower.endsWith(".tif") && !lower.endsWith(".tiff")) {
            throw new BusinessException(400, "RGB 主影像仅支持 TIFF 格式");
        }
    }

    private int resolvePartSize(Integer requested) {
        int partSize = requested == null || requested <= 0
                ? prescriptionAlgorithmConfig.getChunkPartSize()
                : requested;
        if (partSize < MIN_PART_SIZE) {
            partSize = MIN_PART_SIZE;
        }
        if (partSize > MAX_PART_SIZE) {
            partSize = MAX_PART_SIZE;
        }
        return partSize;
    }

    private String formatSizeLabel(long bytes) {
        if (bytes >= 1024L * 1024L * 1024L) {
            return (bytes / (1024L * 1024L * 1024L)) + "GB";
        }
        return (bytes / (1024L * 1024L)) + "MB";
    }
}
