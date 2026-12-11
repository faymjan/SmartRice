package com.smartrice.gis.service.prescription;

import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * RGB 影像空间范围探测（调算法 /rgb/extent），仅详情兜底使用。
 * 上传期不再调用（本地分片后范围由浏览器解析 + 算法结果 bbox 提供）。
 */
@Slf4j
@Service
public class PrescriptionRgbExtentService {

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Value("${rust-fs.client.bucket-name:smart-rice-images}")
    private String rustFsBucketName;

    /**
     * 按 object_key 探测 TIFF 范围（详情兜底使用；上传期不再调用）。
     */
    public List<Double> probeLatLonBboxFromObjectKey(String objectKey) {
        if (!StringUtils.hasText(objectKey)) {
            return null;
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("object_key", objectKey.trim());
        if (StringUtils.hasText(rustFsBucketName)) {
            body.put("bucket", rustFsBucketName.trim());
        }
        try {
            Map<String, Object> resp = prescriptionRgbWebClient.post()
                    .uri("/extent")
                    .headers(this::applyApiKey)
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {
                    })
                    .block(Duration.ofMillis(Math.max(60_000L, prescriptionAlgorithmConfig.getReadTimeoutMs())));
            if (resp == null) {
                return null;
            }
            Object code = resp.get("code");
            if (code instanceof Number n && n.intValue() != 200 && n.intValue() != 0) {
                log.warn("operation=RGB_EXTENT outcome=DOWNSTREAM_REJECTED code={}", code);
                return null;
            }
            Object dataObj = resp.get("data");
            if (!(dataObj instanceof Map<?, ?> raw)) {
                return null;
            }
            Map<String, Object> data = new LinkedHashMap<>();
            raw.forEach((k, v) -> data.put(String.valueOf(k), v));
            List<Double> bbox = extractLonLatBboxFromRaw(data.get("latLonBbox"));
            if (bbox == null) {
                bbox = extractLonLatBboxFromRaw(data.get("lat_lon_bbox"));
            }
            return bbox;
        } catch (WebClientResponseException e) {
            log.warn("operation=RGB_EXTENT outcome=DOWNSTREAM_REJECTED status={}", e.getStatusCode());
            return null;
        } catch (Exception e) {
            log.warn("operation=RGB_EXTENT outcome=FAILED errorClass={}", e.getClass().getSimpleName());
            return null;
        }
    }

    private void applyApiKey(HttpHeaders headers) {
        if (prescriptionAlgorithmConfig != null
                && StringUtils.hasText(prescriptionAlgorithmConfig.getApiKey())) {
            headers.set("X-API-Key", prescriptionAlgorithmConfig.getApiKey().trim());
        }
    }

    @SuppressWarnings("unchecked")
    private static List<Double> extractLonLatBboxFromRaw(Object raw) {
        if (!(raw instanceof List<?> list) || list.size() < 2) {
            return null;
        }
        try {
            Object first = list.get(0);
            if (first instanceof List<?> && list.size() >= 2 && list.get(1) instanceof List<?>) {
                List<?> p0 = (List<?>) first;
                List<?> p1 = (List<?>) list.get(1);
                if (p0.size() < 2 || p1.size() < 2) {
                    return null;
                }
                double south = ((Number) p0.get(0)).doubleValue();
                double west = ((Number) p0.get(1)).doubleValue();
                double north = ((Number) p1.get(0)).doubleValue();
                double east = ((Number) p1.get(1)).doubleValue();
                return List.of(
                        Math.min(west, east),
                        Math.min(south, north),
                        Math.max(west, east),
                        Math.max(south, north));
            }
            if (list.size() >= 4) {
                double a = ((Number) list.get(0)).doubleValue();
                double b = ((Number) list.get(1)).doubleValue();
                double c = ((Number) list.get(2)).doubleValue();
                double d = ((Number) list.get(3)).doubleValue();
                if (Math.abs(a) <= 90 && Math.abs(c) <= 90 && (Math.abs(b) > 90 || Math.abs(d) > 90)) {
                    return List.of(Math.min(b, d), Math.min(a, c), Math.max(b, d), Math.max(a, c));
                }
                return List.of(Math.min(a, c), Math.min(b, d), Math.max(a, c), Math.max(b, d));
            }
        } catch (Exception ignored) {
            return null;
        }
        return null;
    }

}
