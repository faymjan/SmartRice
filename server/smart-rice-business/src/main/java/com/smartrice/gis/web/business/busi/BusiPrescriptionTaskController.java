package com.smartrice.gis.web.business.busi;

import cn.dev33.satoken.annotation.SaCheckRole;
import cn.dev33.satoken.stp.StpUtil;
import com.smartrice.gis.algorithm.facade.BusiAlgorithmFacade;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressSseHub;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressEvent;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskCreateBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskFileBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskQuery;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.prescription.AoiFromFieldsBO;
import com.smartrice.gis.models.bo.prescription.PrescriptionChunkInitBO;
import com.smartrice.gis.models.vo.PrescriptionChunkCompleteVO;
import com.smartrice.gis.models.vo.PrescriptionChunkInitVO;
import com.smartrice.gis.models.vo.PrescriptionChunkStatusVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.models.vo.busi.BusiTaskCleanupJobVO;
import com.smartrice.gis.service.PrescriptionChunkUploadService;
import com.smartrice.gis.service.PrescriptionTaskService;
import com.smartrice.gis.service.RasterScopeService;
import com.smartrice.gis.service.FarmScopedWmsProxyService;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactService;
import com.smartrice.gis.service.busi.BusiPrescriptionTaskService;
import com.smartrice.gis.service.busi.BusiTaskCleanupJobService;
import com.smartrice.gis.service.prescription.PrescriptionCogRangeSupport;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.List;
import java.util.Map;

/**
 * 处方任务新栈 API（busi_*）；旧 /business/prescription-task 保持不动。
 */
@Slf4j
@Validated
@RestController
@RequestMapping("/business/busi/prescription-task")
public class BusiPrescriptionTaskController {

    @Resource
    private BusiPrescriptionTaskService busiPrescriptionTaskService;

    @Resource
    private BusiAlgorithmFacade busiAlgorithmFacade;

    @Resource
    private AlgorithmProgressSseHub algorithmProgressSseHub;

    @Resource
    private PrescriptionChunkUploadService prescriptionChunkUploadService;

    @Resource
    private BusiPrescriptionArtifactService busiPrescriptionArtifactService;

    @Resource
    private PrescriptionTaskService prescriptionTaskService;

    @Resource
    private BusiTaskCleanupJobService busiTaskCleanupJobService;

    @Resource private RasterScopeService rasterScopeService;

    @Resource private FarmScopedWmsProxyService farmScopedWmsProxyService;

    /** AOI / 田块框选（B5：从旧 Controller 迁入，供大屏使用） */
    @PostMapping("/fields/query-by-bbox")
    public Result<List<ScreenSoilFieldVO>> queryFieldsByBbox(@Valid @RequestBody BboxFieldQuery query) {
        return Result.success(prescriptionTaskService.queryFieldsByBbox(query));
    }

    @PostMapping("/aoi/from-fields")
    public Result<Map<String, Object>> buildAoiFromFields(@Valid @RequestBody AoiFromFieldsBO bo) {
        return Result.success(prescriptionTaskService.buildAoiFromFields(bo.getFieldIds()));
    }

    @PostMapping
    public Result<Long> create(@Valid @RequestBody BusiPrescriptionTaskCreateBO bo) {
        return Result.success(busiPrescriptionTaskService.create(bo));
    }

    @PutMapping("/{id}")
    public Result<Void> update(@PathVariable Long id, @Valid @RequestBody BusiPrescriptionTaskCreateBO bo) {
        busiPrescriptionTaskService.update(id, bo);
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        busiPrescriptionTaskService.delete(id);
        return Result.success();
    }

    /** 异步清理 job 分页（管理/运维：失败可查） */
    @GetMapping("/cleanup-jobs")
    @SaCheckRole(UserRoleConstants.ADMIN)
    public PageResult<BusiTaskCleanupJobVO> pageCleanupJobs(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String taskId,
            @RequestParam(required = false) Integer pageNum,
            @RequestParam(required = false) Integer pageSize) {
        int pn = pageNum == null ? 1 : pageNum;
        int ps = pageSize == null ? 10 : pageSize;
        return busiTaskCleanupJobService.page(status, taskId, pn, ps);
    }

    /** failed → pending 重试 */
    @PostMapping("/cleanup-jobs/{jobId}/retry")
    @SaCheckRole(UserRoleConstants.ADMIN)
    public Result<Void> retryCleanupJob(@PathVariable Long jobId) {
        busiTaskCleanupJobService.retryFailed(jobId);
        return Result.success();
    }

    @GetMapping("/{id}")
    public Result<BusiPrescriptionTaskVO> getById(@PathVariable Long id) {
        return Result.success(busiPrescriptionTaskService.getById(id));
    }

    @GetMapping("/page")
    public PageResult<BusiPrescriptionTaskVO> page(BusiPrescriptionTaskQuery query) {
        if (Boolean.TRUE.equals(query.getIncludeTestOnly()) && !StpUtil.hasRole(UserRoleConstants.ADMIN)) {
            throw new BusinessException(403, "includeTestOnly requires ADMIN");
        }
        return busiPrescriptionTaskService.page(query);
    }

    @PostMapping("/{id}/files")
    public Result<Long> addFile(@PathVariable Long id, @Valid @RequestBody BusiPrescriptionTaskFileBO bo) {
        return Result.success(busiPrescriptionTaskService.addFile(id, bo));
    }

    @DeleteMapping("/{id}/files/{fileId}")
    public Result<Void> removeFile(@PathVariable Long id, @PathVariable Long fileId) {
        busiPrescriptionTaskService.removeFile(id, fileId);
        return Result.success();
    }

    @PostMapping("/{id}/upload/chunk/init")
    public Result<PrescriptionChunkInitVO> initChunkUpload(@PathVariable Long id,
                                                           @Valid @RequestBody PrescriptionChunkInitBO bo) {
        return Result.success(prescriptionChunkUploadService.initUpload(id, bo));
    }

    @PostMapping("/{id}/upload/chunk")
    public Result<Void> uploadChunk(@PathVariable Long id,
                                    @RequestParam("uploadSessionId") String uploadSessionId,
                                    @RequestParam("chunkIndex") int chunkIndex,
                                    @RequestParam("file") MultipartFile file) {
        prescriptionChunkUploadService.uploadChunk(id, uploadSessionId, chunkIndex, file);
        return Result.success();
    }

    @PostMapping("/{id}/upload/chunk/complete")
    public Result<PrescriptionChunkCompleteVO> completeChunkUpload(@PathVariable Long id,
                                                                   @RequestParam("uploadSessionId") String uploadSessionId) {
        return Result.success(prescriptionChunkUploadService.completeUpload(id, uploadSessionId));
    }

    @GetMapping("/{id}/upload/chunk/status")
    public Result<PrescriptionChunkStatusVO> getChunkUploadStatus(
            @PathVariable Long id,
            @RequestParam(value = "uploadSessionId", required = false) String uploadSessionId) {
        return Result.success(prescriptionChunkUploadService.getUploadStatus(id, uploadSessionId));
    }

    @PostMapping("/{id}/upload/chunk/abort")
    public Result<Void> abortChunkUpload(@PathVariable Long id,
                                         @RequestParam("uploadSessionId") String uploadSessionId) {
        prescriptionChunkUploadService.abortUpload(id, uploadSessionId);
        return Result.success();
    }

    @PostMapping("/{id}/generate")
    public Result<BusiPrescriptionTaskVO> generate(@PathVariable Long id) {
        return Result.success(busiAlgorithmFacade.generate(id));
    }

    @PostMapping("/{id}/spatial/clip")
    public Result<List<com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile>> clipInputs(
            @PathVariable Long id,
            @RequestParam("confirmed") boolean confirmed) {
        return Result.success(rasterScopeService.clipTaskInputs(id, confirmed));
    }

    @PostMapping("/{id}/files/{fileId}/spatial/inspect")
    public Result<com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile> inspectInputScope(
            @PathVariable Long id, @PathVariable Long fileId) {
        return Result.success(rasterScopeService.inspectAndClassify(id, fileId));
    }

    @PostMapping("/{id}/cancel")
    public Result<Void> cancel(@PathVariable Long id) {
        busiAlgorithmFacade.cancel(id);
        return Result.success();
    }

    @GetMapping(value = "/{id}/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<SseEmitter> events(@PathVariable Long id) {
        // First lookup preserves the existing not-found/data-scope contract.
        // The hub then registers before the second authoritative lookup so a
        // completion between lookup and registration cannot be lost.
        busiPrescriptionTaskService.getById(id);
        SseEmitter emitter = algorithmProgressSseHub.subscribeAfterRegister(
                String.valueOf(id),
                () -> toProgressSnapshot(busiPrescriptionTaskService.getById(id)));
        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .header(HttpHeaders.CACHE_CONTROL, "no-cache, no-transform")
                .header("X-Accel-Buffering", "no")
                .header(HttpHeaders.CONNECTION, "keep-alive")
                .body(emitter);
    }

    private static AlgorithmProgressEvent toProgressSnapshot(BusiPrescriptionTaskVO task) {
        String status = task.getStatus();
        String eventName;
        if (BusiTaskStatusEnum.RUNNING.getCode().equals(status)) {
            eventName = "progress";
        } else if (BusiTaskStatusEnum.SUCCESS.getCode().equals(status)) {
            eventName = "succeeded";
        } else if (BusiTaskStatusEnum.FAILED.getCode().equals(status)) {
            eventName = "failed";
        } else if (BusiTaskStatusEnum.CANCELLED.getCode().equals(status)) {
            eventName = "cancelled";
        } else {
            return null;
        }
        AlgorithmProgressEvent event = new AlgorithmProgressEvent();
        event.setType(task.getAlgorithmMode());
        event.setEvent(eventName);
        event.setPlatformTaskId(String.valueOf(task.getId()));
        event.setAlgorithmTaskId(task.getAlgorithmTaskId());
        event.setProgress(task.getProgress());
        event.setMessage(BusiTaskStatusEnum.FAILED.getCode().equals(status)
                ? task.getErrorMessage() : task.getProgressMessage());
        event.setTs(System.currentTimeMillis() / 1000L);
        event.setPayload(Map.of("authoritative", true, "status", status));
        return event;
    }

    @GetMapping("/{id}/input-preview")
    public Result<Map<String, Object>> inputPreview(@PathVariable Long id) {
        return Result.success(busiPrescriptionArtifactService.getInputPreview(id));
    }

    @GetMapping("/{id}/input/file")
    public ResponseEntity<?> inputFile(@PathVariable Long id) {
        try {
            java.nio.file.Path path = busiPrescriptionArtifactService.requireInputFile(id);
            java.io.InputStream in = java.nio.file.Files.newInputStream(path);
            return ResponseEntity.ok()
                    .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"input.tif\"")
                    .contentType(MediaType.parseMediaType("image/tiff"))
                    .body(new org.springframework.core.io.InputStreamResource(in));
        } catch (com.smartrice.gis.exception.BusinessException e) {
            int status = e.getCode() != null && e.getCode() >= 400 && e.getCode() < 600
                    ? e.getCode() : 400;
            log.warn("busi 输入影像下载失败 taskId={} status={} type={}",
                    id, status, e.getClass().getSimpleName());
            return ResponseEntity.status(status)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(java.util.Map.of("code", status, "msg", publicFailureMessage(status, e.getMessage())));
        } catch (java.io.IOException e) {
            log.error("busi 读取输入影像失败 taskId={} type={}", id, e.getClass().getSimpleName());
            return ResponseEntity.status(500)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(java.util.Map.of("code", 500, "msg", "读取输入影像失败"));
        }
    }

    @GetMapping("/{id}/input/cog")
    public void inputCog(@PathVariable Long id,
                         @RequestHeader(value = HttpHeaders.RANGE, required = false) String rangeHeader,
                         @RequestHeader(value = HttpHeaders.IF_NONE_MATCH, required = false) String ifNoneMatch,
                         @RequestHeader(value = HttpHeaders.IF_MODIFIED_SINCE, required = false) String ifModifiedSince,
                         jakarta.servlet.http.HttpServletResponse response) throws java.io.IOException {
        java.nio.file.Path cog = busiPrescriptionArtifactService.requireInputCogPath(id);
        PrescriptionCogRangeSupport.write(cog, rangeHeader, ifNoneMatch, ifModifiedSince, response);
    }

    @GetMapping("/{id}/download/tif")
    public ResponseEntity<byte[]> downloadTif(@PathVariable Long id) {
        byte[] bytes = busiPrescriptionArtifactService.downloadTif(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"prescription-" + id + ".tif\"")
                .contentType(MediaType.parseMediaType("image/tiff"))
                .body(bytes);
    }

    @GetMapping("/{id}/download/zip")
    public ResponseEntity<?> downloadZip(@PathVariable Long id) {
        try {
            java.io.InputStream in = busiPrescriptionArtifactService.downloadZip(id);
            return ResponseEntity.ok()
                    .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"prescription-" + id + ".zip\"")
                    .contentType(MediaType.parseMediaType("application/zip"))
                    .body(new org.springframework.core.io.InputStreamResource(in));
        } catch (BusinessException e) {
            int status = e.getCode() != null && e.getCode() >= 400 && e.getCode() < 600
                    ? e.getCode() : 500;
            log.warn("busi ZIP 下载失败 taskId={} status={} type={}",
                    id, status, e.getClass().getSimpleName());
            return ResponseEntity.status(status)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of("code", status, "msg", publicFailureMessage(status, e.getMessage())));
        }
    }

    @GetMapping("/{id}/download/tif-url")
    public Result<PresignedUrlResult> downloadTifUrl(@PathVariable Long id) {
        return Result.success(busiPrescriptionArtifactService.getTifPresignedUrl(id));
    }

    @GetMapping("/{id}/download/zip-url")
    public ResponseEntity<?> downloadZipUrl(@PathVariable Long id) {
        try {
            return ResponseEntity.ok(Result.success(busiPrescriptionArtifactService.getZipPresignedUrl(id)));
        } catch (BusinessException e) {
            int status = e.getCode() != null && e.getCode() >= 400 && e.getCode() < 600
                    ? e.getCode() : 500;
            log.warn("busi ZIP 预签名失败 taskId={} status={} type={}",
                    id, status, e.getClass().getSimpleName());
            return ResponseEntity.status(status)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Result.error(status, publicFailureMessage(status, e.getMessage())));
        }
    }

    private static String publicFailureMessage(int status, String message) {
        return status >= 500 ? "服务器内部错误" : String.valueOf(message);
    }

    @PostMapping("/{id}/zip/regenerate")
    public Result<Map<String, Object>> regenerateZip(@PathVariable Long id) {
        return Result.success(busiPrescriptionArtifactService.regenerateZip(id));
    }

    @GetMapping("/{id}/download/preview-url")
    public Result<PresignedUrlResult> downloadPreviewUrl(@PathVariable Long id) {
        return Result.success(busiPrescriptionArtifactService.getPreviewPresignedUrl(id));
    }

    @GetMapping("/{id}/download/overlay")
    public ResponseEntity<byte[]> downloadOverlay(@PathVariable Long id) {
        byte[] bytes = busiPrescriptionArtifactService.downloadOverlay(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"prescription-" + id + "-preview.png\"")
                .contentType(MediaType.IMAGE_PNG)
                .body(bytes);
    }

    @GetMapping("/{id}/download/pdf")
    public ResponseEntity<byte[]> downloadPdf(@PathVariable Long id) {
        byte[] bytes = busiPrescriptionArtifactService.downloadPdf(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"prescription-" + id + "-report.pdf\"")
                .contentType(MediaType.APPLICATION_PDF)
                .body(bytes);
    }

    @GetMapping("/{id}/download/artifact/{artifactName}")
    public ResponseEntity<byte[]> downloadArtifact(@PathVariable Long id,
                                                   @PathVariable String artifactName) {
        byte[] bytes = busiPrescriptionArtifactService.downloadArtifact(id, artifactName);
        MediaType mediaType = MediaType.APPLICATION_OCTET_STREAM;
        String lower = artifactName == null ? "" : artifactName.toLowerCase();
        if (lower.endsWith(".png")) {
            mediaType = MediaType.IMAGE_PNG;
        } else if (lower.endsWith(".pdf")) {
            mediaType = MediaType.APPLICATION_PDF;
        } else if (lower.endsWith(".tif") || lower.endsWith(".tiff")) {
            mediaType = MediaType.parseMediaType("image/tiff");
        }
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"" + artifactName + "\"")
                .contentType(mediaType)
                .body(bytes);
    }

    @GetMapping("/{id}/render-tiles/meta")
    public Result<Map<String, Object>> renderTilesMeta(@PathVariable Long id) {
        return Result.success(busiPrescriptionArtifactService.renderTilesMeta(id));
    }

    @GetMapping("/{id}/map/wms")
    public ResponseEntity<byte[]> farmScopedWms(@PathVariable Long id,
                                                 @RequestParam Map<String, String> params) {
        FarmScopedWmsProxyService.WmsResponse response = farmScopedWmsProxyService.proxy(id, params);
        MediaType type;
        try {
            type = MediaType.parseMediaType(response.contentType());
        } catch (Exception ignored) {
            type = MediaType.APPLICATION_OCTET_STREAM;
        }
        return ResponseEntity.status(response.status())
                .contentType(type)
                .header(HttpHeaders.CACHE_CONTROL, "private, max-age=30")
                .body(response.body());
    }

    @GetMapping("/{id}/render-tiles/{z}/{x}/{y}.png")
    public ResponseEntity<byte[]> renderTile(@PathVariable Long id,
                                           @PathVariable int z,
                                           @PathVariable int x,
                                           @PathVariable int y) {
        byte[] bytes = busiPrescriptionArtifactService.renderTile(id, z, x, y);
        return ResponseEntity.ok()
                .contentType(MediaType.IMAGE_PNG)
                .body(bytes);
    }
}
