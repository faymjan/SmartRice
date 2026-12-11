package com.smartrice.gis.service;

import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.common.response.UploadResult;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.io.OutputStream;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

/**
 * RustFS 对象存储业务服务（承接 Controller 业务逻辑）
 */
public interface RustFsObjectService {

    CompletableFuture<UploadResult> upload(String fileType, MultipartFile file) throws IOException;

    CompletableFuture<java.io.InputStream> download(String key);

    CompletableFuture<Void> delete(String key);

    CompletableFuture<Boolean> exists(String key);

    PresignedUrlResult presignUpload(String key, String contentType);

    PresignedUrlResult presignDownload(String key, Integer expireSeconds);

    Map<String, String> presignDownloadBatch(List<String> objectNameList, Integer expireSeconds);

    /**
     * 按指定 object key 上传字节内容（服务端 PutObject）。
     */
    UploadResult uploadBytes(String key, byte[] data, String contentType);

    /**
     * 将指定子目录下的所有文件打包为 ZIP 并写入输出流。
     */
    void writeFolderAsZip(String folder, OutputStream outputStream) throws IOException;
}
