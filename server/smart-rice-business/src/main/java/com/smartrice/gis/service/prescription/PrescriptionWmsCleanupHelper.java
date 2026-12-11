package com.smartrice.gis.service.prescription;

import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.reactive.function.client.WebClient;

/**
 * 处方 WMS / 算法 run 清理门面。
 * <p>
 * 历史实现曾调用不存在的 {@code POST /api/unpublish-wms}。
 * 现统一走算法 {@code DELETE /api/runs/{runId}}（卫星侧会 best-effort unpublish GeoServer）。
 */
@Slf4j
public final class PrescriptionWmsCleanupHelper {

    private PrescriptionWmsCleanupHelper() {
    }

    public static void unpublishPrescriptionWms(WebClient satelliteWebClient,
                                                WebClient rgbWebClient,
                                                String algorithmMode,
                                                String artifactManifestJson,
                                                ObjectMapper objectMapper,
                                                Long taskId) {
        unpublishPrescriptionWms(
                satelliteWebClient,
                rgbWebClient,
                algorithmMode,
                null,
                artifactManifestJson,
                null,
                objectMapper,
                taskId);
    }

    public static PrescriptionAlgorithmRunCleanupHelper.CleanupSummary unpublishPrescriptionWms(
            WebClient satelliteWebClient,
            WebClient rgbWebClient,
            String algorithmMode,
            String algorithmTaskId,
            String artifactManifestJson,
            String resultJson,
            ObjectMapper objectMapper,
            Long taskId) {
        return PrescriptionAlgorithmRunCleanupHelper.deleteAlgorithmRunBestEffort(
                satelliteWebClient,
                rgbWebClient,
                algorithmMode,
                algorithmTaskId,
                artifactManifestJson,
                resultJson,
                objectMapper,
                taskId);
    }
}
