package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.prescription.PrescriptionChunkInitBO;
import com.smartrice.gis.models.vo.PrescriptionChunkCompleteVO;
import com.smartrice.gis.models.vo.PrescriptionChunkInitVO;
import com.smartrice.gis.models.vo.PrescriptionChunkStatusVO;
import org.springframework.web.multipart.MultipartFile;

/**
 * RGB 本地分片上传服务：分片落 Java 本地盘，complete 合并为 image.tif 后落账。
 * 替代原 MinIO 分片直传链路（不再依赖对象存储与预签名）。
 */
public interface PrescriptionChunkUploadService {

    PrescriptionChunkInitVO initUpload(Long taskId, PrescriptionChunkInitBO bo);

    void uploadChunk(Long taskId, String uploadSessionId, int chunkIndex, MultipartFile file);

    PrescriptionChunkCompleteVO completeUpload(Long taskId, String uploadSessionId);

    PrescriptionChunkStatusVO getUploadStatus(Long taskId, String uploadSessionId);

    void abortUpload(Long taskId, String uploadSessionId);

    void abortActiveUploadIfPresent(Long taskId);
}
