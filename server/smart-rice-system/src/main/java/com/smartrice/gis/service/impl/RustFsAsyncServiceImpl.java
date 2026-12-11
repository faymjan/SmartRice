package com.smartrice.gis.service.impl;

import com.smartrice.gis.common.response.UploadResult;
import com.smartrice.gis.service.RustFsService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.core.async.AsyncRequestBody;
import software.amazon.awssdk.core.async.AsyncResponseTransformer;
import software.amazon.awssdk.services.s3.S3AsyncClient;
import software.amazon.awssdk.services.s3.model.*;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;

@Slf4j
@Service
@RequiredArgsConstructor
@ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "true")
public class RustFsAsyncServiceImpl implements RustFsService {

    private final S3AsyncClient s3AsyncClient;
    @Qualifier("s3AsyncUploadExecutor")
    private final ExecutorService s3AsyncUploadExecutor;

    @Override
    public CompletableFuture<UploadResult> upload(String bucketName, String key, InputStream inputStream, long contentLength, String contentType) {
        PutObjectRequest request = PutObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .contentType(contentType)
                .build();

        return s3AsyncClient.putObject(
                        request,
                        AsyncRequestBody.fromInputStream(inputStream, contentLength, s3AsyncUploadExecutor)
                )
                .thenApply(response -> {
                    log.info("storageOperation=UPLOAD_ASYNC outcome=SUCCEEDED eTag={}", response.eTag());
                    return UploadResult.build(key, contentType, response.eTag());
                })
                .whenComplete((unused, ex) -> {
                    if (ex != null) {
                        log.error("storageOperation=UPLOAD_ASYNC outcome=FAILED errorClass={}", errorClass(unwrapException(ex)));
                    }
                });
    }

    @Override
    public CompletableFuture<InputStream> download(String bucketName, String key) {
        GetObjectRequest request = GetObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .build();

        return s3AsyncClient.getObject(request, AsyncResponseTransformer.toBytes())
                .thenApply(responseBytes -> {
                    log.info("storageOperation=DOWNLOAD_ASYNC outcome=SUCCEEDED");
                    return (InputStream) new ByteArrayInputStream(responseBytes.asByteArray());
                })
                .whenComplete((unused, ex) -> {
                    if (ex != null) {
                        log.error("storageOperation=DOWNLOAD_ASYNC outcome=FAILED errorClass={}", errorClass(unwrapException(ex)));
                    }
                });
    }

    @Override
    public CompletableFuture<Void> delete(String bucketName, String key) {
        DeleteObjectRequest request = DeleteObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .build();

        return s3AsyncClient.deleteObject(request)
                .thenAccept(response -> log.info("storageOperation=DELETE_ASYNC outcome=SUCCEEDED"))
                .whenComplete((unused, ex) -> {
                    if (ex != null) {
                        log.error("storageOperation=DELETE_ASYNC outcome=FAILED errorClass={}", errorClass(unwrapException(ex)));
                    }
                });
    }

    @Override
    public CompletableFuture<Boolean> exists(String bucketName, String key) {
        HeadObjectRequest request = HeadObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .build();

        return s3AsyncClient.headObject(request)
                .thenApply(response -> true)
                .exceptionally(ex -> {
                    Throwable cause = unwrapException(ex);
                    if (isObjectNotFound(cause)) {
                        log.info("storageOperation=EXISTS_ASYNC outcome=NOT_FOUND requestId={}",
                                extractRequestId(cause));
                        return false;
                    }
                    log.error("storageOperation=EXISTS_ASYNC outcome=FAILED requestId={} errorClass={}",
                            extractRequestId(cause), errorClass(cause));
                    throw new CompletionException(cause);
                });
    }

    private Throwable unwrapException(Throwable throwable) {
        if (throwable instanceof CompletionException && throwable.getCause() != null) {
            return throwable.getCause();
        }
        return throwable;
    }

    private boolean isObjectNotFound(Throwable throwable) {
        if (throwable instanceof NoSuchKeyException) {
            return true;
        }
        if (throwable instanceof S3Exception s3Exception) {
            return s3Exception.statusCode() == 404;
        }
        return false;
    }

    private String extractRequestId(Throwable throwable) {
        if (throwable instanceof S3Exception s3Exception) {
            return s3Exception.requestId();
        }
        return "N/A";
    }

    private String errorClass(Throwable throwable) {
        return throwable == null ? "UnknownStorageFailure" : throwable.getClass().getSimpleName();
    }
}
