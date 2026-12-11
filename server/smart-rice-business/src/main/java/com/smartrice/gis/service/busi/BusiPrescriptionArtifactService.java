package com.smartrice.gis.service.busi;

import com.smartrice.gis.common.response.PresignedUrlResult;

import java.io.InputStream;
import java.nio.file.Path;
import java.util.Map;

/**
 * busi 任务产物：下载 / 预览 / 瓦片（读 busi_* + 共享盘 / zip_package）。
 */
public interface BusiPrescriptionArtifactService {

    Map<String, Object> getInputPreview(Long taskId);

    Path requireInputFile(Long taskId);

    Path requireInputCogPath(Long taskId);

    byte[] downloadTif(Long taskId);

    InputStream downloadZip(Long taskId);

    byte[] downloadOverlay(Long taskId);

    byte[] downloadPdf(Long taskId);

    byte[] downloadArtifact(Long taskId, String artifactName);

    PresignedUrlResult getTifPresignedUrl(Long taskId);

    PresignedUrlResult getZipPresignedUrl(Long taskId);

    PresignedUrlResult getPreviewPresignedUrl(Long taskId);

    Map<String, Object> renderTilesMeta(Long taskId);

    byte[] renderTile(Long taskId, int z, int x, int y);

    Map<String, Object> regenerateZip(Long taskId);
}
