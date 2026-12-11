package com.smartrice.gis.service;

import com.smartrice.gis.common.response.UploadResult;

import java.io.InputStream;
import java.util.concurrent.CompletableFuture;

public interface RustFsService {

    /**
     * 上传文件
     */
    CompletableFuture<UploadResult> upload(String bucketName, String key, InputStream inputStream, long contentLength, String contentType);

    /**
     * 下载文件
     */
    CompletableFuture<InputStream> download(String bucketName, String key);

    /**
     * 删除文件
     */
    CompletableFuture<Void> delete(String bucketName, String key);

    /**
     * 文件是否存在
     */
    CompletableFuture<Boolean> exists(String bucketName, String key);
}