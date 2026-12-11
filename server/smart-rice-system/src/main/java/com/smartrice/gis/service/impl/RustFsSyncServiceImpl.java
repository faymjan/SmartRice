package com.smartrice.gis.service.impl;

import com.smartrice.gis.common.response.UploadResult;
import com.smartrice.gis.service.RustFsService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;

import java.io.InputStream;
import java.util.concurrent.CompletableFuture;

@Slf4j
@Service
@RequiredArgsConstructor
@ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "false", matchIfMissing = true)
public class RustFsSyncServiceImpl implements RustFsService {

    private final S3Client s3Client;

    @Override
    public CompletableFuture<UploadResult> upload(String bucketName, String key, InputStream inputStream, long contentLength, String contentType) {
        try {
            PutObjectRequest request = PutObjectRequest.builder()
                    .bucket(bucketName)
                    .key(key)
                    .contentType(contentType)
                    .build();

            PutObjectResponse response = s3Client.putObject(
                    request,
                    RequestBody.fromInputStream(inputStream, contentLength)
            );

            log.info("storageOperation=UPLOAD outcome=SUCCEEDED eTag={}", response.eTag());
            return CompletableFuture.completedFuture(UploadResult.build(key, contentType, response.eTag()));
        } catch (Exception e) {
            log.error("storageOperation=UPLOAD outcome=FAILED errorClass={}", errorClass(e));
            return CompletableFuture.failedFuture(e);
        }
    }

    @Override
    public CompletableFuture<InputStream> download(String bucketName, String key) {
        try {
            GetObjectRequest request = GetObjectRequest.builder()
                    .bucket(bucketName)
                    .key(key)
                    .build();

            ResponseInputStream<GetObjectResponse> stream = s3Client.getObject(request);
            log.info("storageOperation=DOWNLOAD outcome=SUCCEEDED");
            return CompletableFuture.completedFuture(stream);
        } catch (Exception e) {
            log.error("storageOperation=DOWNLOAD outcome=FAILED errorClass={}", errorClass(e));
            return CompletableFuture.failedFuture(e);
        }
    }

    @Override
    public CompletableFuture<Void> delete(String bucketName, String key) {
        try {
            DeleteObjectRequest request = DeleteObjectRequest.builder()
                    .bucket(bucketName)
                    .key(key)
                    .build();

            s3Client.deleteObject(request);
            log.info("storageOperation=DELETE outcome=SUCCEEDED");
            return CompletableFuture.completedFuture(null);
        } catch (Exception e) {
            log.error("storageOperation=DELETE outcome=FAILED errorClass={}", errorClass(e));
            return CompletableFuture.failedFuture(e);
        }
    }

    @Override
    public CompletableFuture<Boolean> exists(String bucketName, String key) {
        try {
            HeadObjectRequest request = HeadObjectRequest.builder()
                    .bucket(bucketName)
                    .key(key)
                    .build();
            s3Client.headObject(request);
            return CompletableFuture.completedFuture(true);
        } catch (NoSuchKeyException e) {
            log.info("storageOperation=EXISTS outcome=NOT_FOUND requestId={}", extractRequestId(e));
            return CompletableFuture.completedFuture(false);
        } catch (S3Exception e) {
            if (e.statusCode() == 404) {
                log.info("storageOperation=EXISTS outcome=NOT_FOUND requestId={}", extractRequestId(e));
                return CompletableFuture.completedFuture(false);
            }
            log.error("storageOperation=EXISTS outcome=FAILED requestId={} errorClass={}",
                    extractRequestId(e), errorClass(e));
            return CompletableFuture.failedFuture(e);
        } catch (Exception e) {
            log.error("storageOperation=EXISTS outcome=FAILED requestId=N/A errorClass={}", errorClass(e));
            return CompletableFuture.failedFuture(e);
        }
    }

    private String extractRequestId(S3Exception e) {
        return e.requestId() == null ? "N/A" : e.requestId();
    }

    private String errorClass(Throwable throwable) {
        return throwable == null ? "UnknownStorageFailure" : throwable.getClass().getSimpleName();
    }
}
