package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.exception.GeoServerUnavailableException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.mapper.WmsServiceMapper;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

@Service
public class FarmScopedWmsProxyService {
    private static final Logger log = LoggerFactory.getLogger(FarmScopedWmsProxyService.class);
    private long outageStartedAt;
    private long outageLastReportedAt;
    private int outageFailureCount;
    private static final Set<String> ALLOWED_REQUESTS = Set.of("GETMAP", "GETLEGENDGRAPHIC", "GETFEATUREINFO");
    private static final Set<String> ALLOWED_PARAMS = Set.of(
            "SERVICE", "VERSION", "REQUEST", "LAYERS", "LAYER", "STYLE", "STYLES", "FORMAT", "TRANSPARENT",
            "SRS", "CRS", "BBOX", "WIDTH", "HEIGHT", "QUERY_LAYERS", "INFO_FORMAT", "FEATURE_COUNT",
            "X", "Y", "I", "J", "TILED", "DPI", "MAP_RESOLUTION", "FORMAT_OPTIONS", "LEGEND_OPTIONS"
    );

    @Resource private BusiPrescriptionTaskMapper taskMapper;
    @Resource private WmsServiceMapper wmsServiceMapper;
    @Resource private FarmScopeService farmScopeService;
    @Resource private ObjectMapper objectMapper;

    @Value("${GEOSERVER_BASE_URL:http://127.0.0.1:8080/geoserver}")
    private String geoserverBaseUrl;

    private final HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public WmsResponse proxy(Long taskId, Map<String, String> requestParams) {
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null || !"VALID".equals(task.getScopeStatus())) {
            throw new BusinessException(404, "处方任务不存在");
        }
        farmScopeService.requireTaskAccess(taskId, task.getFarmId());

        Map<String, String> params = normalizeParams(requestParams);
        String request = params.getOrDefault("REQUEST", "").toUpperCase(Locale.ROOT);
        if (!ALLOWED_REQUESTS.contains(request)) {
            throw new BusinessException(400, "WMS request is not allowed");
        }
        Set<String> registeredLayers = registeredLayers(task.getArtifactManifest());
        Set<String> requestedLayers = requestedLayers(params);
        if (registeredLayers.isEmpty() || requestedLayers.isEmpty() || !registeredLayers.containsAll(requestedLayers)) {
            throw new BusinessException(404, "地图图层不存在");
        }

        return proxyTrusted(params);
    }

    /**
     * Proxies a non-task business layer only when it is explicitly registered to
     * the active, authorized Farm. Unresolved legacy rows deliberately fail closed.
     */
    public WmsResponse proxyFarmLayer(Map<String, String> requestParams) {
        Long farmId = farmScopeService.requireActiveFarm(null);
        Map<String, String> params = normalizeParams(requestParams);
        String request = params.getOrDefault("REQUEST", "").toUpperCase(Locale.ROOT);
        if (!ALLOWED_REQUESTS.contains(request)) {
            throw new BusinessException(400, "WMS request is not allowed");
        }
        Set<String> requested = requestedLayers(params);
        if (requested.isEmpty()) {
            throw new BusinessException(400, "WMS layer is required");
        }
        Set<String> allowed = registeredFarmLayerNames(farmId);
        if (!allowed.containsAll(requested)) {
            throw new BusinessException(404, "地图图层不存在");
        }
        return proxyTrusted(params);
    }

    /**
     * Returns only the WMS layer names that are explicitly valid for the active
     * Farm. Callers use this to avoid issuing proxy requests for unregistered
     * legacy layer names; an empty registry deliberately returns an empty set.
     */
    public Set<String> listAvailableFarmLayerNames() {
        return registeredFarmLayerNames(farmScopeService.requireActiveFarm(null));
    }

    /** Proxies an authenticated, explicitly allow-listed product layer. */
    public WmsResponse proxyRegisteredProductLayer(Map<String, String> requestParams, Set<String> allowedLayers) {
        Map<String, String> params = normalizeParams(requestParams);
        String request = params.getOrDefault("REQUEST", "").toUpperCase(Locale.ROOT);
        if (!ALLOWED_REQUESTS.contains(request)) {
            throw new BusinessException(400, "WMS request is not allowed");
        }
        Set<String> requested = requestedLayers(params);
        if (requested.isEmpty() || allowedLayers == null || !allowedLayers.containsAll(requested)) {
            throw new BusinessException(404, "地图图层不存在");
        }
        return proxyTrusted(params);
    }

    private Set<String> registeredFarmLayerNames(Long farmId) {
        List<TbWmsService> registered = wmsServiceMapper.selectList(
                new LambdaQueryWrapper<TbWmsService>()
                        .eq(TbWmsService::getFarmId, farmId)
                        .eq(TbWmsService::getScopeStatus, "VALID")
                        .eq(TbWmsService::getStatus, 1)
                        .eq(TbWmsService::getNodeType, 2));
        Set<String> allowed = new HashSet<>();
        for (TbWmsService row : registered) {
            if (!StringUtils.hasText(row.getGeoserverLayerName())) continue;
            String name = row.getGeoserverLayerName().trim();
            allowed.add(name);
            if (StringUtils.hasText(row.getGeoserverWorkspace())) {
                allowed.add(row.getGeoserverWorkspace().trim() + ":" + name);
            }
        }
        return allowed;
    }

    private WmsResponse proxyTrusted(Map<String, String> params) {
        URI target = trustedWmsUri(params);
        try {
            HttpRequest upstream = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofSeconds(20))
                    .header("Accept", "image/png,application/vnd.ogc.se_xml,application/xml;q=0.8,*/*;q=0.1")
                    .GET()
                    .build();
            HttpResponse<byte[]> response = httpClient.send(upstream, HttpResponse.BodyHandlers.ofByteArray());
            recordUpstreamRecovery();
            String contentType = response.headers().firstValue("Content-Type").orElse("application/octet-stream");
            return new WmsResponse(response.statusCode(), contentType, response.body());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new BusinessException(503, "本地 GeoServer 请求中断");
        } catch (Exception e) {
            recordUpstreamFailure(e);
            throw new GeoServerUnavailableException(e);
        }
    }

    private synchronized void recordUpstreamFailure(Exception cause) {
        long now = System.currentTimeMillis();
        outageFailureCount++;
        if (outageStartedAt == 0) {
            outageStartedAt = now;
            outageLastReportedAt = now;
            log.error("dependency=GeoServer outcome=UNAVAILABLE phase=FIRST_FAILURE errorClass={}",
                    cause.getClass().getSimpleName());
        } else if (now - outageLastReportedAt >= 30_000) {
            outageLastReportedAt = now;
            log.error("dependency=GeoServer outcome=UNAVAILABLE failureCount={} errorClass={}",
                    outageFailureCount, cause.getClass().getSimpleName());
        }
    }

    private synchronized void recordUpstreamRecovery() {
        if (outageStartedAt != 0) {
            log.info("dependency=GeoServer outcome=RECOVERED previousFailureCount={}", outageFailureCount);
            outageStartedAt = 0;
            outageLastReportedAt = 0;
            outageFailureCount = 0;
        }
    }

    private Map<String, String> normalizeParams(Map<String, String> requestParams) {
        Map<String, String> result = new HashMap<>();
        if (requestParams == null) return result;
        requestParams.forEach((key, value) -> {
            String normalized = key == null ? "" : key.toUpperCase(Locale.ROOT);
            if (ALLOWED_PARAMS.contains(normalized) && StringUtils.hasText(value)) result.put(normalized, value.trim());
        });
        result.putIfAbsent("SERVICE", "WMS");
        return result;
    }

    private Set<String> registeredLayers(String manifestJson) {
        Set<String> layers = new HashSet<>();
        if (!StringUtils.hasText(manifestJson)) return layers;
        try {
            JsonNode root = objectMapper.readTree(manifestJson);
            List<JsonNode> services = new ArrayList<>();
            if (root.path("mapServices").isArray()) root.path("mapServices").forEach(services::add);
            if (root.path("map_services").isArray()) root.path("map_services").forEach(services::add);
            if (root.path("mapService").isObject()) services.add(root.path("mapService"));
            for (JsonNode service : services) {
                addLayers(layers, firstText(service, "wmsGetmapLayers", "wms_getmap_layers", "layerName", "layer_name"));
            }
        } catch (Exception ignored) {
            return Set.of();
        }
        return layers;
    }

    private Set<String> requestedLayers(Map<String, String> params) {
        Set<String> layers = new HashSet<>();
        addLayers(layers, params.get("LAYERS"));
        addLayers(layers, params.get("LAYER"));
        addLayers(layers, params.get("QUERY_LAYERS"));
        return layers;
    }

    private void addLayers(Set<String> target, String raw) {
        if (!StringUtils.hasText(raw)) return;
        for (String layer : raw.split(",")) if (StringUtils.hasText(layer)) target.add(layer.trim());
    }

    private String firstText(JsonNode node, String... keys) {
        for (String key : keys) {
            if (node.hasNonNull(key) && StringUtils.hasText(node.path(key).asText())) return node.path(key).asText();
        }
        return null;
    }

    private URI trustedWmsUri(Map<String, String> params) {
        String base = geoserverBaseUrl == null ? "" : geoserverBaseUrl.trim().replaceAll("/+$", "");
        URI baseUri = URI.create(base);
        if (!("http".equalsIgnoreCase(baseUri.getScheme()) || "https".equalsIgnoreCase(baseUri.getScheme()))
                || baseUri.getHost() == null) {
            throw new BusinessException(500, "GeoServer base URL is invalid");
        }
        String query = params.entrySet().stream().sorted(Map.Entry.comparingByKey())
                .map(e -> encode(e.getKey()) + "=" + encode(e.getValue()))
                .reduce((a, b) -> a + "&" + b).orElse("");
        return URI.create(base + "/wms?" + query);
    }

    private String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8).replace("+", "%20");
    }

    public record WmsResponse(int status, String contentType, byte[] body) { }
}
