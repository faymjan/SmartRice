package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.TbPrescriptionArchiveTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.PrescriptionArchiveTaskService;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.prescription.PrescriptionArtifactStorageHelper;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

/**
 * 归档台账：读写 {@code busi_prescription_task.archive_manifest} JSONB；
 * 定时扫描 pending → 上传 MinIO；运维 retry/cancel 写回 JSONB。
 */
@Slf4j
@Service
public class PrescriptionArchiveTaskServiceImpl implements PrescriptionArchiveTaskService {

    private static final int SCAN_LIMIT = 20;

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource
    private ObjectMapper objectMapper;

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    @Value("${rust-fs.client.bucket-name:smart-rice-images}")
    private String rustFsBucketName;

    private ThreadPoolExecutor archiveExecutor;
    private final Map<Long, Object> taskLocks = new ConcurrentHashMap<>();

    @PostConstruct
    public void init() {
        int core = Math.max(1, prescriptionAlgorithmConfig.getArchiveCorePoolSize());
        int max = Math.max(core, prescriptionAlgorithmConfig.getArchiveMaxPoolSize());
        int queue = Math.max(1, prescriptionAlgorithmConfig.getArchiveQueueCapacity());
        archiveExecutor = new ThreadPoolExecutor(core, max, 60L, TimeUnit.SECONDS,
                new LinkedBlockingQueue<>(queue), new NamedThreadFactory("prescription-archive"));
    }

    @PreDestroy
    public void destroy() {
        if (archiveExecutor != null) {
            archiveExecutor.shutdown();
        }
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void enqueueBatch(Long taskId, String prescriptionRel, String previewRel, String taskDir) {
        if (taskId == null) {
            return;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(taskId);
        if (busi == null) {
            log.warn("RGB 归档登记跳过：busi 任务不存在 taskId={}", taskId);
            return;
        }
        List<TbPrescriptionArchiveTask> incoming = buildArchiveItems(taskId, prescriptionRel, previewRel, taskDir);
        if (incoming.isEmpty()) {
            log.info("RGB 归档登记无条目 taskId={}", taskId);
            return;
        }
        Map<String, Object> root = parseManifest(busi.getArchiveManifest());
        List<Map<String, Object>> items = readItems(root);
        Date now = new Date();
        for (TbPrescriptionArchiveTask item : incoming) {
            int idx = indexByArchiveType(items, item.getArchiveType());
            if (idx < 0) {
                items.add(toItemMap(item));
                continue;
            }
            Map<String, Object> existing = items.get(idx);
            String status = asString(existing.get("status"));
            if (STATUS_FAILED.equals(status) || STATUS_CANCELLED.equals(status)) {
                existing.put("status", STATUS_PENDING);
                existing.put("sourceType", item.getSourceType());
                existing.put("sourcePath", item.getSourcePath());
                existing.put("objectKey", item.getObjectKey());
                existing.put("bucket", item.getBucket());
                existing.put("retryCount", 0);
                existing.put("errorMessage", null);
                existing.put("nextRetryAt", now);
                existing.put("updatedTime", now);
                existing.put("finishedTime", null);
            }
        }
        root.put("items", items);
        busi.setArchiveManifest(writeJson(root));
        busi.setUpdateTime(now);
        busiPrescriptionTaskMapper.updateById(busi);
        log.info("RGB 归档任务登记(archive_manifest) taskId={} items={}", taskId, incoming.size());
    }

    private List<TbPrescriptionArchiveTask> buildArchiveItems(Long taskId, String prescriptionRel,
                                                              String previewRel, String taskDir) {
        List<TbPrescriptionArchiveTask> items = new ArrayList<>();
        int maxRetry = Math.max(0, prescriptionAlgorithmConfig.getArchiveAutoRetryMax());
        Date now = new Date();
        String bucket = rustFsBucketName;

        Path inputPath = Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize()
                .resolve(String.valueOf(taskId)).resolve("image.tif");
        if (Files.isRegularFile(inputPath)) {
            items.add(newItem(taskId, TYPE_INPUT_IMAGE, SOURCE_LOCAL_PATH, inputPath.toString(), bucket,
                    PrescriptionArtifactStorageHelper.inputTifKey(taskId), maxRetry, now));
        }
        if (StringUtils.hasText(prescriptionRel)) {
            items.add(newItem(taskId, TYPE_PRESCRIPTION_TIF, SOURCE_ALGORITHM_REL, prescriptionRel.trim(), bucket,
                    PrescriptionArtifactStorageHelper.prescriptionTifKey(taskId), maxRetry, now));
        }
        if (StringUtils.hasText(previewRel)) {
            items.add(newItem(taskId, TYPE_PREVIEW_TIF, SOURCE_ALGORITHM_REL, previewRel.trim(), bucket,
                    PrescriptionArtifactStorageHelper.previewTifKey(taskId), maxRetry, now));
        }
        if (StringUtils.hasText(taskDir)) {
            items.add(newItem(taskId, TYPE_ANALYSIS_PDF, SOURCE_ALGORITHM_REL,
                    joinRel(taskDir, "analysis_report_rgb.pdf"), bucket,
                    PrescriptionArtifactStorageHelper.analysisPdfKey(taskId), maxRetry, now));
            for (Map.Entry<String, String> e : PrescriptionArtifactStorageHelper.THEMATIC_STORAGE_NAMES.entrySet()) {
                String fileName = e.getValue();
                items.add(newItem(taskId, TYPE_THEMATIC + fileName, SOURCE_ALGORITHM_REL,
                        joinRel(taskDir, fileName + "_thematic_rgb.png"), bucket,
                        PrescriptionArtifactStorageHelper.thematicKey(taskId, fileName), maxRetry, now));
            }
        }
        return items;
    }

    private TbPrescriptionArchiveTask newItem(Long taskId, String archiveType, String sourceType,
                                              String sourcePath, String bucket, String objectKey,
                                              int maxRetry, Date now) {
        TbPrescriptionArchiveTask item = new TbPrescriptionArchiveTask();
        item.setId(IdWorker.getId());
        item.setPrescriptionTaskId(taskId);
        item.setArchiveType(archiveType);
        item.setSourceType(sourceType);
        item.setSourcePath(sourcePath);
        item.setBucket(bucket);
        item.setObjectKey(objectKey);
        item.setStatus(STATUS_PENDING);
        item.setRetryCount(0);
        item.setMaxRetry(maxRetry);
        item.setNextRetryAt(now);
        item.setCreatedTime(now);
        item.setUpdatedTime(now);
        return item;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public TbPrescriptionArchiveTask retry(Long archiveTaskId) {
        LocatedItem located = requireLocatedItem(archiveTaskId);
        Map<String, Object> raw = located.raw();
        String status = asString(raw.get("status"));
        if (STATUS_SUCCESS.equals(status)) {
            throw new BusinessException(400, "归档已成功，无需重试");
        }
        Date now = new Date();
        raw.put("status", STATUS_PENDING);
        raw.put("errorMessage", null);
        raw.put("nextRetryAt", now);
        raw.put("updatedTime", now);
        raw.put("finishedTime", null);
        persistItem(located.busi(), located.items(), located.index(), raw);
        return fromItemMap(located.busi().getId(), raw);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void cancel(Long archiveTaskId) {
        LocatedItem located = requireLocatedItem(archiveTaskId);
        Map<String, Object> raw = located.raw();
        String status = asString(raw.get("status"));
        if (STATUS_SUCCESS.equals(status) || STATUS_CANCELLED.equals(status)) {
            return;
        }
        Date now = new Date();
        raw.put("status", STATUS_CANCELLED);
        raw.put("updatedTime", now);
        raw.put("finishedTime", now);
        persistItem(located.busi(), located.items(), located.index(), raw);
    }

    @Override
    public PageResult<TbPrescriptionArchiveTask> page(Integer pageNum, Integer pageSize,
                                                      Long prescriptionTaskId, String archiveType, String status) {
        int pn = pageNum == null || pageNum < 1 ? 1 : pageNum;
        int ps = pageSize == null || pageSize < 1 ? 10 : Math.min(pageSize, 100);

        List<TbPrescriptionArchiveTask> all = new ArrayList<>();
        if (prescriptionTaskId != null) {
            BusiPrescriptionTask one = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
            if (one != null) {
                all.addAll(itemsOf(one));
            }
        } else {
            for (BusiPrescriptionTask task : listTasksWithArchive()) {
                all.addAll(itemsOf(task));
            }
        }

        List<TbPrescriptionArchiveTask> filtered = all.stream()
                .filter(i -> !StringUtils.hasText(archiveType) || archiveType.equals(i.getArchiveType()))
                .filter(i -> !StringUtils.hasText(status) || status.equals(i.getStatus()))
                .sorted(Comparator.comparing(TbPrescriptionArchiveTask::getCreatedTime,
                        Comparator.nullsLast(Comparator.reverseOrder())))
                .collect(Collectors.toList());

        long total = filtered.size();
        int from = Math.min((pn - 1) * ps, filtered.size());
        int to = Math.min(from + ps, filtered.size());
        return PageResult.success(filtered.subList(from, to), total);
    }

    @Override
    public Map<String, Object> summary(Long prescriptionTaskId) {
        Map<String, Object> out = new LinkedHashMap<>();
        if (prescriptionTaskId == null) {
            out.put("archiveStatus", "none");
            out.put("total", 0);
            out.put("success", 0);
            out.put("failed", 0);
            out.put("pending", 0);
            out.put("running", 0);
            out.put("items", List.of());
            return out;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        List<TbPrescriptionArchiveTask> items = busi == null ? List.of() : itemsOf(busi);
        items = items.stream()
                .sorted(Comparator.comparing(TbPrescriptionArchiveTask::getArchiveType,
                        Comparator.nullsLast(String::compareTo)))
                .collect(Collectors.toList());

        int success = 0;
        int failed = 0;
        int pending = 0;
        int running = 0;
        for (TbPrescriptionArchiveTask item : items) {
            String st = item.getStatus();
            if (STATUS_SUCCESS.equals(st)) {
                success++;
            } else if (STATUS_FAILED.equals(st)) {
                failed++;
            } else if (STATUS_PENDING.equals(st)) {
                pending++;
            } else if (STATUS_RUNNING.equals(st)) {
                running++;
            }
        }
        out.put("archiveStatus", resolveArchiveStatus(items.size(), success, failed, pending, running));
        out.put("total", items.size());
        out.put("success", success);
        out.put("failed", failed);
        out.put("pending", pending);
        out.put("running", running);
        out.put("items", items);
        return out;
    }

    private String resolveArchiveStatus(int total, int success, int failed, int pending, int running) {
        if (total == 0) {
            return "none";
        }
        if (running > 0) {
            return "running";
        }
        if (pending > 0) {
            return "pending";
        }
        if (failed > 0 && success > 0) {
            return "partial";
        }
        if (failed > 0) {
            return "failed";
        }
        return "success";
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void deleteByTaskId(Long prescriptionTaskId) {
        if (prescriptionTaskId == null) {
            return;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            return;
        }
        busi.setArchiveManifest("{}");
        busi.setUpdateTime(new Date());
        busiPrescriptionTaskMapper.updateById(busi);
        taskLocks.remove(prescriptionTaskId);
    }

    @Override
    @Scheduled(fixedDelayString = "${rice-algorithms.prescription.archive-scan-interval-ms:10000}")
    public void scanAndExecute() {
        if (archiveExecutor == null) {
            return;
        }
        Date now = new Date();
        List<TbPrescriptionArchiveTask> pending = new ArrayList<>();
        for (BusiPrescriptionTask task : listTasksWithArchive()) {
            for (TbPrescriptionArchiveTask item : itemsOf(task)) {
                if (!STATUS_PENDING.equals(item.getStatus())) {
                    continue;
                }
                Date next = item.getNextRetryAt();
                if (next != null && next.after(now)) {
                    continue;
                }
                pending.add(item);
                if (pending.size() >= SCAN_LIMIT) {
                    break;
                }
            }
            if (pending.size() >= SCAN_LIMIT) {
                break;
            }
        }
        if (pending.isEmpty()) {
            return;
        }
        AtomicInteger submitted = new AtomicInteger();
        for (TbPrescriptionArchiveTask item : pending) {
            try {
                archiveExecutor.submit(() -> executeItem(item));
                submitted.incrementAndGet();
            } catch (Exception e) {
                log.warn("operation=RGB_ARCHIVE_SUBMIT outcome=FAILED archiveItemId={} errorClass={}",
                        item.getId(), e.getClass().getSimpleName());
            }
        }
        if (submitted.get() > 0) {
            log.info("RGB 归档扫描提交 count={} firstTaskId={}", submitted.get(), pending.get(0).getPrescriptionTaskId());
        }
    }

    private void executeItem(TbPrescriptionArchiveTask item) {
        Long taskId = item.getPrescriptionTaskId();
        Object lock = taskLocks.computeIfAbsent(taskId, k -> new Object());
        synchronized (lock) {
            try {
                LocatedItem located = findLocatedItem(item.getId());
                if (located == null) {
                    return;
                }
                Map<String, Object> raw = located.raw();
                if (!STATUS_PENDING.equals(asString(raw.get("status")))) {
                    return;
                }
                Date now = new Date();
                raw.put("status", STATUS_RUNNING);
                raw.put("startedTime", now);
                raw.put("updatedTime", now);
                persistItem(located.busi(), located.items(), located.index(), raw);

                TbPrescriptionArchiveTask fresh = fromItemMap(taskId, raw);
                UploadOutcome outcome = doUpload(fresh);
                markSuccess(taskId, fresh.getId(), outcome.sizeBytes());
                log.info("operation=RGB_ARCHIVE outcome=SUCCEEDED taskId={} type={} bytes={}",
                        taskId, fresh.getArchiveType(), outcome.sizeBytes());
            } catch (Exception e) {
                handleFailure(item, e);
            } finally {
                taskLocks.remove(taskId);
            }
        }
    }

    private record UploadOutcome(long sizeBytes) {
    }

    private UploadOutcome doUpload(TbPrescriptionArchiveTask item) {
        String contentType = resolveContentType(item.getArchiveType());
        byte[] bytes;
        if (SOURCE_LOCAL_PATH.equals(item.getSourceType())) {
            Path path = Paths.get(item.getSourcePath());
            if (!Files.isRegularFile(path)) {
                throw new BusinessException(500, "本地归档源文件不存在：" + item.getSourcePath());
            }
            try {
                bytes = Files.readAllBytes(path);
            } catch (Exception e) {
                throw new BusinessException(500, "读取本地归档源文件失败：" + e.getMessage());
            }
        } else {
            bytes = resolveAlgorithmBytes(item.getSourcePath());
            if (bytes == null || bytes.length == 0) {
                throw new BusinessException(404, "算法产物不存在或为空：" + item.getSourcePath());
            }
        }
        rustFsObjectService.uploadBytes(item.getObjectKey(), bytes, contentType);
        return new UploadOutcome(bytes.length);
    }

    private void markSuccess(Long taskId, Long archiveItemId, long sizeBytes) {
        LocatedItem located = findLocatedItem(archiveItemId);
        if (located == null) {
            return;
        }
        Map<String, Object> raw = located.raw();
        Date now = new Date();
        raw.put("status", STATUS_SUCCESS);
        raw.put("errorMessage", null);
        raw.put("finishedTime", now);
        raw.put("updatedTime", now);
        persistItem(located.busi(), located.items(), located.index(), raw);
        updateArtifactManifestAfterArchive(fromItemMap(taskId, raw), sizeBytes);
    }

    private void handleFailure(TbPrescriptionArchiveTask item, Exception e) {
        LocatedItem located = findLocatedItem(item.getId());
        if (located == null) {
            return;
        }
        Map<String, Object> raw = located.raw();
        if (STATUS_CANCELLED.equals(asString(raw.get("status")))) {
            return;
        }
        int retryCount = (toInteger(raw.get("retryCount")) == null ? 0 : toInteger(raw.get("retryCount"))) + 1;
        String errorClass = e.getClass().getSimpleName();
        Date now = new Date();
        raw.put("retryCount", retryCount);
        raw.put("errorMessage", errorClass);
        raw.put("finishedTime", now);
        raw.put("updatedTime", now);
        int maxRetry = toInteger(raw.get("maxRetry")) == null ? 0 : toInteger(raw.get("maxRetry"));
        if (retryCount <= maxRetry) {
            raw.put("status", STATUS_PENDING);
            long backoffMs = prescriptionAlgorithmConfig.getArchiveRetryBackoffMs() * (long) retryCount;
            raw.put("nextRetryAt", new Date(System.currentTimeMillis() + backoffMs));
            log.warn("operation=RGB_ARCHIVE outcome=RETRY taskId={} type={} attempt={} maxAttempt={} errorClass={}",
                    item.getPrescriptionTaskId(), item.getArchiveType(), retryCount, maxRetry, errorClass);
        } else {
            raw.put("status", STATUS_FAILED);
            log.error("operation=RGB_ARCHIVE outcome=FAILED taskId={} type={} attempt={} errorClass={}",
                    item.getPrescriptionTaskId(), item.getArchiveType(), retryCount, errorClass);
        }
        persistItem(located.busi(), located.items(), located.index(), raw);
    }

    /** 上传成功后回写 busi.artifactManifest.storage */
    private void updateArtifactManifestAfterArchive(TbPrescriptionArchiveTask item, long sizeBytes) {
        BusiPrescriptionTask task = busiPrescriptionTaskMapper.selectById(item.getPrescriptionTaskId());
        if (task == null) {
            return;
        }
        Map<String, Object> manifest = readJsonMap(task.getArtifactManifest());
        if (manifest == null) {
            manifest = new LinkedHashMap<>();
        }
        Map<String, Object> storage = asMap(manifest.get("storage"));
        if (storage == null) {
            storage = new LinkedHashMap<>();
        }
        Map<String, Object> objects = asMap(storage.get("objects"));
        if (objects == null) {
            objects = new LinkedHashMap<>();
        }
        Map<String, Object> meta = new LinkedHashMap<>();
        meta.put("objectKey", item.getObjectKey());
        meta.put("contentType", resolveContentType(item.getArchiveType()));
        meta.put("sizeBytes", sizeBytes);
        meta.put("status", "uploaded");
        objects.put(storageKeyName(item.getArchiveType()), meta);
        storage.put("objects", objects);
        storage.put("backend", "rustfs");
        storage.put("bucket", item.getBucket());
        storage.put("uploadedAt", Instant.now().toString());
        storage.put("status", "complete");
        manifest.put("storage", storage);
        appendPresignUrls(manifest, task.getId(), objects);
        try {
            task.setArtifactManifest(objectMapper.writeValueAsString(manifest));
            task.setUpdateTime(new Date());
            busiPrescriptionTaskMapper.updateById(task);
        } catch (JsonProcessingException e) {
            log.warn("operation=RGB_ARCHIVE_MANIFEST_PERSIST outcome=FAILED taskId={} errorClass={}",
                    task.getId(), e.getClass().getSimpleName());
        }
    }

    private void appendPresignUrls(Map<String, Object> manifest, Long taskId, Map<String, Object> objects) {
        String base = "/business/busi/prescription-task/" + taskId;
        if (isUploaded(objects, "prescriptionTif")) {
            manifest.put("prescriptionTifPresignUrl", base + "/download/tif-url");
        }
        if (isUploaded(objects, "previewTif")) {
            manifest.put("previewPresignUrl", base + "/download/preview-url");
        }
        if (isUploaded(objects, "analysisPdf")) {
            manifest.put("pdfAvailable", true);
        }
        List<String> thematicReady = new ArrayList<>();
        for (String storageKey : PrescriptionArtifactStorageHelper.THEMATIC_STORAGE_NAMES.keySet()) {
            if (isUploaded(objects, storageKey)) {
                thematicReady.add(PrescriptionArtifactStorageHelper.THEMATIC_STORAGE_NAMES.get(storageKey)
                        + "_thematic_rgb.png");
            }
        }
        if (!thematicReady.isEmpty()) {
            manifest.put("thematicAvailable", thematicReady);
        }
    }

    private static boolean isUploaded(Map<String, Object> objects, String storageKey) {
        Map<String, Object> meta = asMap(objects.get(storageKey));
        return meta != null && "uploaded".equals(meta.get("status"));
    }

    private String storageKeyName(String archiveType) {
        return switch (archiveType) {
            case TYPE_INPUT_IMAGE -> "input";
            case TYPE_PRESCRIPTION_TIF -> "prescriptionTif";
            case TYPE_PREVIEW_TIF -> "previewTif";
            case TYPE_ANALYSIS_PDF -> "analysisPdf";
            default -> {
                if (archiveType != null && archiveType.startsWith(TYPE_THEMATIC)) {
                    String name = archiveType.substring(TYPE_THEMATIC.length());
                    yield "thematic" + Character.toUpperCase(name.charAt(0)) + name.substring(1);
                }
                yield archiveType;
            }
        };
    }

    private String resolveContentType(String archiveType) {
        if (TYPE_PREVIEW_TIF.equals(archiveType) || (archiveType != null && archiveType.startsWith(TYPE_THEMATIC))) {
            return "image/png";
        }
        if (TYPE_ANALYSIS_PDF.equals(archiveType)) {
            return "application/pdf";
        }
        return "image/tiff";
    }

    /** 优先共享盘相对路径，失败再 HTTP 拉算法产物 */
    private byte[] resolveAlgorithmBytes(String relPath) {
        if (!StringUtils.hasText(relPath)) {
            return null;
        }
        Path local = Paths.get(prescriptionAlgorithmConfig.getUploadTempDir())
                .toAbsolutePath().normalize()
                .resolve(relPath.replace("\\", "/"));
        if (Files.isRegularFile(local)) {
            try {
                return Files.readAllBytes(local);
            } catch (Exception e) {
                log.warn("operation=RGB_ARCHIVE_SHARED_FILE_READ outcome=FAILED errorClass={}",
                        e.getClass().getSimpleName());
            }
        }
        return fetchAlgorithmBytes(relPath);
    }

    private byte[] fetchAlgorithmBytes(String relPath) {
        try {
            return prescriptionRgbWebClient.get()
                    .uri("/rgb/download/" + encodePath(relPath))
                    .headers(h -> {
                        if (prescriptionAlgorithmConfig != null
                                && StringUtils.hasText(prescriptionAlgorithmConfig.getApiKey())) {
                            h.set("X-API-Key", prescriptionAlgorithmConfig.getApiKey().trim());
                        }
                    })
                    .retrieve()
                    .bodyToMono(byte[].class)
                    .block(Duration.ofMillis(Math.max(60_000L, prescriptionAlgorithmConfig.getReadTimeoutMs())));
        } catch (Exception e) {
            log.warn("operation=RGB_ARCHIVE_RUNTIME_DOWNLOAD outcome=FAILED errorClass={}",
                    e.getClass().getSimpleName());
            return null;
        }
    }

    private String encodePath(String relPath) {
        String encoded = relPath.replace("\\", "/");
        String[] segments = encoded.split("/");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < segments.length; i++) {
            if (i > 0) {
                sb.append('/');
            }
            sb.append(java.net.URLEncoder.encode(segments[i], StandardCharsets.UTF_8).replace("+", "%20"));
        }
        return sb.toString();
    }

    private record LocatedItem(BusiPrescriptionTask busi, List<Map<String, Object>> items, int index) {
        Map<String, Object> raw() {
            return items.get(index);
        }
    }

    private LocatedItem requireLocatedItem(Long archiveTaskId) {
        LocatedItem located = findLocatedItem(archiveTaskId);
        if (located == null) {
            throw new BusinessException(404, "归档任务不存在");
        }
        return located;
    }

    private LocatedItem findLocatedItem(Long archiveTaskId) {
        if (archiveTaskId == null) {
            return null;
        }
        for (BusiPrescriptionTask task : listTasksWithArchive()) {
            Map<String, Object> root = parseManifest(task.getArchiveManifest());
            List<Map<String, Object>> items = readItems(root);
            for (int i = 0; i < items.size(); i++) {
                if (Objects.equals(archiveTaskId, toLong(items.get(i).get("id")))) {
                    return new LocatedItem(task, items, i);
                }
            }
        }
        return null;
    }

    private void persistItem(BusiPrescriptionTask busi, List<Map<String, Object>> items, int index,
                             Map<String, Object> raw) {
        items.set(index, raw);
        Map<String, Object> root = parseManifest(busi.getArchiveManifest());
        root.put("items", items);
        busi.setArchiveManifest(writeJson(root));
        busi.setUpdateTime(new Date());
        busiPrescriptionTaskMapper.updateById(busi);
    }

    private List<BusiPrescriptionTask> listTasksWithArchive() {
        return busiPrescriptionTaskMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTask>()
                        .apply("archive_manifest IS NOT NULL AND archive_manifest::text <> '{}'::text")
                        .orderByAsc(BusiPrescriptionTask::getUpdateTime));
    }

    private List<TbPrescriptionArchiveTask> itemsOf(BusiPrescriptionTask busi) {
        Map<String, Object> root = parseManifest(busi.getArchiveManifest());
        List<Map<String, Object>> rawItems = readItems(root);
        List<TbPrescriptionArchiveTask> out = new ArrayList<>(rawItems.size());
        for (Map<String, Object> raw : rawItems) {
            out.add(fromItemMap(busi.getId(), raw));
        }
        return out;
    }

    private Map<String, Object> parseManifest(String raw) {
        if (!StringUtils.hasText(raw) || "{}".equals(raw.trim())) {
            return new LinkedHashMap<>();
        }
        try {
            Map<String, Object> map = objectMapper.readValue(raw, new TypeReference<>() {
            });
            return map == null ? new LinkedHashMap<>() : new LinkedHashMap<>(map);
        } catch (Exception e) {
            return new LinkedHashMap<>();
        }
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> readItems(Map<String, Object> root) {
        Object itemsObj = root.get("items");
        if (!(itemsObj instanceof List<?> list)) {
            return new ArrayList<>();
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object o : list) {
            if (o instanceof Map<?, ?> map) {
                Map<String, Object> copy = new LinkedHashMap<>();
                map.forEach((k, v) -> copy.put(String.valueOf(k), v));
                out.add(copy);
            }
        }
        return out;
    }

    private int indexByArchiveType(List<Map<String, Object>> items, String archiveType) {
        for (int i = 0; i < items.size(); i++) {
            if (Objects.equals(archiveType, asString(items.get(i).get("archiveType")))) {
                return i;
            }
        }
        return -1;
    }

    private Map<String, Object> toItemMap(TbPrescriptionArchiveTask item) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", item.getId());
        m.put("archiveType", item.getArchiveType());
        m.put("sourceType", item.getSourceType());
        m.put("sourcePath", item.getSourcePath());
        m.put("bucket", item.getBucket());
        m.put("objectKey", item.getObjectKey());
        m.put("status", item.getStatus());
        m.put("retryCount", item.getRetryCount());
        m.put("maxRetry", item.getMaxRetry());
        m.put("nextRetryAt", item.getNextRetryAt());
        m.put("errorMessage", item.getErrorMessage());
        m.put("startedTime", item.getStartedTime());
        m.put("finishedTime", item.getFinishedTime());
        m.put("createdTime", item.getCreatedTime());
        m.put("updatedTime", item.getUpdatedTime());
        return m;
    }

    private TbPrescriptionArchiveTask fromItemMap(Long taskId, Map<String, Object> m) {
        TbPrescriptionArchiveTask item = new TbPrescriptionArchiveTask();
        item.setId(toLong(m.get("id")));
        item.setPrescriptionTaskId(taskId);
        item.setArchiveType(asString(m.get("archiveType")));
        item.setSourceType(asString(m.get("sourceType")));
        item.setSourcePath(asString(m.get("sourcePath")));
        item.setBucket(asString(m.get("bucket")));
        item.setObjectKey(firstNonBlank(asString(m.get("objectKey")), asString(m.get("object_key"))));
        item.setStatus(asString(m.get("status")));
        item.setRetryCount(toInt(m.get("retryCount"), m.get("retry_count")));
        item.setMaxRetry(toInt(m.get("maxRetry"), m.get("max_retry")));
        item.setNextRetryAt(toDate(m.get("nextRetryAt"), m.get("next_retry_at")));
        item.setErrorMessage(firstNonBlank(asString(m.get("errorMessage")), asString(m.get("error_message"))));
        item.setStartedTime(toDate(m.get("startedTime"), m.get("started_time")));
        item.setFinishedTime(toDate(m.get("finishedTime"), m.get("finished_time")));
        item.setCreatedTime(toDate(m.get("createdTime"), m.get("created_time")));
        item.setUpdatedTime(toDate(m.get("updatedTime"), m.get("updated_time")));
        return item;
    }

    private String writeJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value == null ? Map.of() : value);
        } catch (Exception e) {
            return "{}";
        }
    }

    private String joinRel(String taskDir, String fileName) {
        String dir = taskDir.replace("\\", "/");
        while (dir.startsWith("/")) {
            dir = dir.substring(1);
        }
        return dir + "/" + fileName;
    }

    private Map<String, Object> readJsonMap(String json) {
        if (!StringUtils.hasText(json)) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (Exception e) {
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asMap(Object value) {
        if (value instanceof Map<?, ?> map) {
            Map<String, Object> out = new LinkedHashMap<>();
            map.forEach((k, v) -> out.put(String.valueOf(k), v));
            return out;
        }
        return null;
    }

    private static String truncate(String text, int max) {
        if (text == null) {
            return "";
        }
        return text.length() <= max ? text : text.substring(0, max);
    }

    private static String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private static String firstNonBlank(String a, String b) {
        if (StringUtils.hasText(a)) {
            return a;
        }
        return StringUtils.hasText(b) ? b : null;
    }

    private static Long toLong(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number n) {
            return n.longValue();
        }
        try {
            return Long.parseLong(String.valueOf(value).trim());
        } catch (Exception e) {
            return null;
        }
    }

    private static Integer toInt(Object primary, Object fallback) {
        Integer v = toInteger(primary);
        return v != null ? v : toInteger(fallback);
    }

    private static Integer toInteger(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number n) {
            return n.intValue();
        }
        try {
            return Integer.parseInt(String.valueOf(value).trim());
        } catch (Exception e) {
            return null;
        }
    }

    private static Date toDate(Object primary, Object fallback) {
        Date v = parseDate(primary);
        return v != null ? v : parseDate(fallback);
    }

    private static Date parseDate(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Date d) {
            return d;
        }
        if (value instanceof Number n) {
            return new Date(n.longValue());
        }
        String text = String.valueOf(value).trim();
        if (!StringUtils.hasText(text)) {
            return null;
        }
        try {
            return Date.from(Instant.parse(text));
        } catch (Exception ignored) {
        }
        try {
            return new Date(Long.parseLong(text));
        } catch (Exception e) {
            return null;
        }
    }

    static final class NamedThreadFactory implements java.util.concurrent.ThreadFactory {
        private final AtomicInteger seq = new AtomicInteger(1);
        private final String prefix;

        NamedThreadFactory(String prefix) {
            this.prefix = prefix;
        }

        @Override
        public Thread newThread(Runnable r) {
            Thread t = new Thread(r, prefix + "-" + seq.getAndIncrement());
            t.setDaemon(true);
            return t;
        }
    }
}
