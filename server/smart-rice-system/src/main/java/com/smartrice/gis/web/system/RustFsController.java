package com.smartrice.gis.web.system;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.response.UploadResult;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.service.RustFsObjectService;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.io.IOException;
import java.io.InputStream;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

/**
 * OSS对象存储服务接口
 */
@RestController
@RequestMapping("/rustfs")
@RequiredArgsConstructor
@SaCheckRole(UserRoleConstants.ADMIN)
@Slf4j
public class RustFsController {

    private final RustFsObjectService rustFsObjectService;

    /**
     * 文件上传
     */
    @PostMapping("/upload")
    public CompletableFuture<Result<UploadResult>> upload(
            @RequestParam(value = "type") @NotEmpty(message = "文件类型不能为空") String fileType,
            @RequestParam("file") @NotNull(message = "文件不能为空") MultipartFile file
    ) throws IOException {
        return rustFsObjectService.upload(fileType, file)
                .thenApply(Result::success)
                .exceptionally(ex -> internalStorageFailure("上传", ex));
    }

    /**
     * 文件下载（浏览器直接下载）
     */
    @GetMapping("/download")
    public CompletableFuture<ResponseEntity<StreamingResponseBody>> download(
            @RequestParam("key") String key
    ) {
        return rustFsObjectService.download(key)
                .thenApply(inputStream -> {
                    StreamingResponseBody stream = outputStream -> {
                        try (InputStream in = inputStream) {
                            in.transferTo(outputStream);
                            outputStream.flush();
                        }
                    };

                    String encodedFileName = URLEncoder.encode(key, StandardCharsets.UTF_8).replace("+", "%20");
                    String contentDisposition = "attachment;filename*=UTF-8''" + encodedFileName;

                    return ResponseEntity.ok()
                            .header(HttpHeaders.CONTENT_DISPOSITION, contentDisposition)
                            .contentType(MediaType.APPLICATION_OCTET_STREAM)
                            .body(stream);
                })
                .exceptionally(ex -> ResponseEntity.status(org.springframework.http.HttpStatus.NOT_FOUND).body(null));
    }

    /**
     * 下载子目录下所有文件（打包为 ZIP）。
     */
    @GetMapping("/download-folder")
    public ResponseEntity<StreamingResponseBody> downloadFolder(@RequestParam("folder") String folder) {
        try {
            String normalizedFolder = folder == null ? "" : folder.trim();
            while (normalizedFolder.startsWith("/")) {
                normalizedFolder = normalizedFolder.substring(1);
            }
            if (normalizedFolder.isEmpty()) {
                return ResponseEntity.badRequest().body(null);
            }
            final String folderKey = normalizedFolder;
            String zipName = normalizedFolder.endsWith("/")
                    ? normalizedFolder.substring(0, normalizedFolder.length() - 1)
                    : normalizedFolder;
            int slashIndex = zipName.lastIndexOf('/');
            if (slashIndex >= 0) {
                zipName = zipName.substring(slashIndex + 1);
            }
            if (zipName.isEmpty()) {
                zipName = "folder";
            }
            String encodedFileName = URLEncoder.encode(zipName + ".zip", StandardCharsets.UTF_8).replace("+", "%20");
            String contentDisposition = "attachment;filename*=UTF-8''" + encodedFileName;

            StreamingResponseBody stream = outputStream -> rustFsObjectService.writeFolderAsZip(folderKey, outputStream);
            return ResponseEntity.ok()
                    .header(HttpHeaders.CONTENT_DISPOSITION, contentDisposition)
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .body(stream);
        } catch (Exception e) {
            return ResponseEntity.status(org.springframework.http.HttpStatus.INTERNAL_SERVER_ERROR).body(null);
        }
    }

    /**
     * 文件删除
     */
    @DeleteMapping("/delete")
    public CompletableFuture<Result<Void>> delete(
            @RequestParam("key") String key
    ) {
        return rustFsObjectService.delete(key)
                .thenApply(unused -> Result.<Void>success())
                .exceptionally(ex -> internalStorageFailure("删除", ex));
    }

    /**
     * 判断文件是否存在
     */
    @GetMapping("/exists")
    public CompletableFuture<Result<Boolean>> exists(
            @RequestParam("key") String key
    ) {
        return rustFsObjectService.exists(key)
                .thenApply(Result::success)
                .exceptionally(ex -> internalStorageFailure("检查对象", ex));
    }

    /**
     * 生成上传预签名 URL
     */
    @GetMapping("/presign/upload")
    public Result<PresignedUrlResult> presignUpload(
            @RequestParam("key") String key,
            @RequestParam(value = "contentType", defaultValue = "application/octet-stream") String contentType
    ) {
        try {
            PresignedUrlResult result = rustFsObjectService.presignUpload(key, contentType);
            if (result == null || result.getUrl() == null || result.getUrl().isEmpty()) {
                return Result.error("生成上传预签名URL失败");
            }
            return Result.success(result);
        } catch (Exception e) {
            log.warn("对象存储操作失败 operation=生成上传预签名URL type={}", e.getClass().getName());
            return Result.error(HttpStatus.INTERNAL_SERVER_ERROR.getCode(), "生成上传预签名URL失败");
        }
    }

    /**
     * 生成下载预签名 URL
     */
    @GetMapping("/presign/download")
    public Result<PresignedUrlResult> presignDownload(@RequestParam("key") String key) {
        try {
            PresignedUrlResult result = rustFsObjectService.presignDownload(key, null);
            if (result == null || result.getUrl() == null || result.getUrl().isEmpty()) {
                return Result.error("生成下载预签名URL失败");
            }
            return Result.success(result);
        } catch (Exception e) {
            log.warn("对象存储操作失败 operation=生成下载预签名URL type={}", e.getClass().getName());
            return Result.error(HttpStatus.INTERNAL_SERVER_ERROR.getCode(), "生成下载预签名URL失败");
        }
    }

    /**
     * 生成对象的预签名 GET URL（用于通用预览/下载）。
     */
    @GetMapping("/preview")
    public Result<PresignedUrlResult> preview(@RequestParam("objectName") String objectName,
                                              @RequestParam(value = "expireSeconds", required = false) Integer expireSeconds) {
        if (objectName == null || objectName.trim().isEmpty()) {
            return Result.error("objectName 不能为空");
        }
        PresignedUrlResult result = rustFsObjectService.presignDownload(objectName, expireSeconds);
        if (result == null || result.getUrl() == null || result.getUrl().isEmpty()) {
            return Result.error("预签名地址生成失败");
        }
        return Result.success(result);
    }

    /**
     * 批量生成对象的预签名 GET URL。
     */
    @PostMapping("/preview/batch")
    public Result<Map<String, String>> previewBatch(@RequestBody List<String> objectNameList,
                                                    @RequestParam(value = "expireSeconds", required = false) Integer expireSeconds) {
        if (objectNameList == null || objectNameList.isEmpty()) {
            return Result.success(new HashMap<>());
        }
        Map<String, String> urlMap = rustFsObjectService.presignDownloadBatch(objectNameList, expireSeconds);
        return Result.success(urlMap);
    }

    private <T> Result<T> internalStorageFailure(String operation, Throwable throwable) {
        log.warn("对象存储操作失败 operation={} type={}", operation, throwable.getClass().getName());
        return Result.error(HttpStatus.INTERNAL_SERVER_ERROR.getCode(), operation + "失败");
    }
}
