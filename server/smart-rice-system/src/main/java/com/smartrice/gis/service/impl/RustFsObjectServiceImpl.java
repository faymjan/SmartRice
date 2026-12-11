package com.smartrice.gis.service.impl;

import cn.hutool.core.io.FileUtil;
import cn.hutool.core.lang.Snowflake;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.common.response.UploadResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.enums.OssObjectType;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.RustFsService;
import com.smartrice.gis.utils.StringUtils;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Request;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Response;
import software.amazon.awssdk.services.s3.model.S3Object;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedGetObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedPutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

@Service
@RequiredArgsConstructor
public class RustFsObjectServiceImpl implements RustFsObjectService {

    private final RustFsService rustFsService;
    private final S3Presigner s3Presigner;
    private final ObjectProvider<S3Client> s3ClientProvider;
    private final Snowflake snowflake;

    @Value("${rust-fs.client.bucket-name}")
    private String bucketName;
    @Value("${rust-fs.client.presign-expire-seconds:900}")
    private long presignExpireSeconds;

    @Override
    public CompletableFuture<UploadResult> upload(String fileType, MultipartFile file) throws IOException {
        if (StringUtils.isEmpty(fileType) || OssObjectType.getByCode(fileType) == null) {
            throw new BusinessException("invalid file type");
        }
        if (Objects.isNull(file)) {
            throw new BusinessException("invalid file");
        }
        String originalFileName = Objects.requireNonNullElse(file.getOriginalFilename(), "");
        String suffix = FileUtil.getSuffix(originalFileName);
        String generatedName = snowflake.nextIdStr();
        String objectKey = (fileType + "/" + generatedName + (suffix == null || suffix.isBlank() ? "" : "." + suffix)).trim();
        objectKey = normalizeObjectName(objectKey);
        InputStream inputStream = file.getInputStream();
        long contentLength = file.getSize();
        String contentType = file.getContentType();
        try {
            return rustFsService.upload(bucketName, objectKey, inputStream, contentLength, contentType)
                    .whenComplete((unused, failure) -> closeQuietly(inputStream));
        } catch (RuntimeException failure) {
            closeQuietly(inputStream);
            throw failure;
        }
    }

    @Override
    public CompletableFuture<InputStream> download(String key) {
        return rustFsService.download(bucketName, normalizeObjectName(key));
    }

    @Override
    public CompletableFuture<Void> delete(String key) {
        return rustFsService.delete(bucketName, normalizeObjectName(key));
    }

    @Override
    public CompletableFuture<Boolean> exists(String key) {
        return rustFsService.exists(bucketName, normalizeObjectName(key));
    }

    @Override
    public PresignedUrlResult presignUpload(String key, String contentType) {
        String normalizedKey = normalizeObjectName(key);
        String resolvedContentType = (contentType == null || contentType.trim().isEmpty())
                ? "application/octet-stream"
                : contentType;
        PutObjectRequest objectRequest = PutObjectRequest.builder()
                .bucket(bucketName)
                .key(normalizedKey)
                .contentType(resolvedContentType)
                .build();
        PutObjectPresignRequest presignRequest = PutObjectPresignRequest.builder()
                .signatureDuration(Duration.ofSeconds(resolveExpireSeconds(null)))
                .putObjectRequest(objectRequest)
                .build();
        PresignedPutObjectRequest signedRequest = s3Presigner.presignPutObject(presignRequest);
        return PresignedUrlResult.builder()
                .key(normalizedKey)
                .method("PUT")
                .url(signedRequest.url().toString())
                .expireInSeconds(resolveExpireSeconds(null))
                .build();
    }

    @Override
    public PresignedUrlResult presignDownload(String key, Integer expireSeconds) {
        String normalizedKey = normalizeObjectName(key);
        long expire = resolveExpireSeconds(expireSeconds);
        GetObjectRequest objectRequest = GetObjectRequest.builder()
                .bucket(bucketName)
                .key(normalizedKey)
                .build();
        GetObjectPresignRequest presignRequest = GetObjectPresignRequest.builder()
                .signatureDuration(Duration.ofSeconds(expire))
                .getObjectRequest(objectRequest)
                .build();
        PresignedGetObjectRequest signedRequest = s3Presigner.presignGetObject(presignRequest);
        return PresignedUrlResult.builder()
                .key(normalizedKey)
                .method("GET")
                .url(signedRequest.url().toString())
                .expireInSeconds(expire)
                .build();
    }

    @Override
    public Map<String, String> presignDownloadBatch(List<String> objectNameList, Integer expireSeconds) {
        Map<String, String> urlMap = new HashMap<>();
        if (objectNameList == null || objectNameList.isEmpty()) {
            return urlMap;
        }
        for (String objectName : objectNameList) {
            if (objectName == null || objectName.trim().isEmpty()) {
                urlMap.put(objectName, null);
                continue;
            }
            PresignedUrlResult result = presignDownload(objectName, expireSeconds);
            urlMap.put(objectName, result == null ? null : result.getUrl());
        }
        return urlMap;
    }

    @Override
    public UploadResult uploadBytes(String key, byte[] data, String contentType) {
        if (data == null || data.length == 0) {
            throw new BusinessException("upload bytes is empty");
        }
        String normalizedKey = normalizeObjectName(key);
        String resolvedContentType = (contentType == null || contentType.trim().isEmpty())
                ? "application/octet-stream"
                : contentType;
        try {
            return rustFsService.upload(
                    bucketName,
                    normalizedKey,
                    new ByteArrayInputStream(data),
                    data.length,
                    resolvedContentType
            ).join();
        } catch (Exception e) {
            throw new BusinessException("upload object failed: " + normalizedKey);
        }
    }

    @Override
    public void writeFolderAsZip(String folder, OutputStream outputStream) throws IOException {
        S3Client s3Client = s3ClientProvider.getIfAvailable();
        if (s3Client == null) {
            throw new IllegalStateException("当前为异步 S3 模式，未装配 S3Client，暂不支持目录打包下载");
        }
        String folderPrefix = normalizeFolderPrefix(folder);

        try (ZipOutputStream zipOut = new ZipOutputStream(outputStream)) {
            String continuationToken = null;
            do {
                ListObjectsV2Request.Builder reqBuilder = ListObjectsV2Request.builder()
                        .bucket(bucketName)
                        .prefix(folderPrefix)
                        .maxKeys(1000);
                if (continuationToken != null && !continuationToken.isEmpty()) {
                    reqBuilder.continuationToken(continuationToken);
                }
                ListObjectsV2Response listResp = s3Client.listObjectsV2(reqBuilder.build());

                for (S3Object object : listResp.contents()) {
                    String key = object.key();
                    if (key == null || key.isBlank() || key.endsWith("/")) {
                        continue;
                    }
                    String entryName = key.startsWith(folderPrefix) ? key.substring(folderPrefix.length()) : key;
                    if (entryName.isBlank()) {
                        continue;
                    }
                    ZipEntry entry = new ZipEntry(normalizeObjectName(entryName));
                    zipOut.putNextEntry(entry);
                    GetObjectRequest getReq = GetObjectRequest.builder()
                            .bucket(bucketName)
                            .key(key)
                            .build();
                    try (ResponseInputStream<GetObjectResponse> in = s3Client.getObject(getReq)) {
                        in.transferTo(zipOut);
                    }
                    zipOut.closeEntry();
                }
                continuationToken = listResp.nextContinuationToken();
            } while (continuationToken != null && !continuationToken.isEmpty());
            zipOut.finish();
            zipOut.flush();
        }
    }

    private String normalizeObjectName(String objectName) {
        return ObjectStorageKeyPolicy.normalizeObjectName(objectName);
    }

    private String normalizeFolderPrefix(String folder) {
        return ObjectStorageKeyPolicy.normalizeFolderPrefix(folder);
    }

    private void closeQuietly(InputStream inputStream) {
        try {
            inputStream.close();
        } catch (IOException ignored) {
            // The upload result remains authoritative; stream cleanup failure
            // must not rewrite a successful persisted object as failed.
        }
    }

    private long resolveExpireSeconds(Integer expireSeconds) {
        long value = expireSeconds == null ? presignExpireSeconds : expireSeconds;
        return Math.max(60L, Math.min(value, 3600L));
    }
}
