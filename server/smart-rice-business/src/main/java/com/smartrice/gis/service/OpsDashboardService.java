package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.RiceAlgorithmsConfig;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.HeadBucketRequest;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Request;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Response;

import java.net.URI;
import java.net.ConnectException;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;

/**
 * Read-only operational dashboard aggregation.
 *
 * <p>The summary intentionally avoids remote provider probes and full object-store scans.
 * Results are cached for 30 seconds so one dashboard refresh does not fan out into repeated
 * database, storage, and service checks.</p>
 */
@Service
public class OpsDashboardService {

    private static final Logger log = LoggerFactory.getLogger(OpsDashboardService.class);
    private static final Duration CACHE_TTL = Duration.ofSeconds(30);
    private static final Duration HTTP_TIMEOUT = Duration.ofSeconds(3);
    private static final int MINIO_OBJECT_SAMPLE_LIMIT = 1000;

    private final JdbcTemplate jdbcTemplate;
    private final RedisConnectionFactory redisConnectionFactory;
    private final ObjectProvider<S3Client> s3ClientProvider;
    private final RiceAlgorithmsConfig algorithmsConfig;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final String minioBucket;
    private final String geoserverBaseUrl;
    private final String geoserverUser;
    private final String geoserverCredential;
    private final String canonicalCultivationUrl;
    private final String canonicalRgbUrl;
    private final String canonicalUavUrl;
    private final String canonicalSatelliteUrl;

    private volatile CachedSummary cachedSummary;

    public OpsDashboardService(
            JdbcTemplate jdbcTemplate,
            RedisConnectionFactory redisConnectionFactory,
            ObjectProvider<S3Client> s3ClientProvider,
            RiceAlgorithmsConfig algorithmsConfig,
            ObjectMapper objectMapper,
            @Value("${rust-fs.client.bucket-name:}") String minioBucket,
            @Value("${GEOSERVER_BASE_URL:http://127.0.0.1:8080/geoserver}") String geoserverBaseUrl,
            @Value("${GEOSERVER_USER:admin}") String geoserverUser,
            @Value("${GEOSERVER_PASSWORD:}") String geoserverCredential,
            @Value("${CANONICAL_CULTIVATION_URL:http://127.0.0.1:18001}") String canonicalCultivationUrl,
            @Value("${CANONICAL_RGB_URL:http://127.0.0.1:18256}") String canonicalRgbUrl,
            @Value("${CANONICAL_UAV_URL:http://127.0.0.1:18255}") String canonicalUavUrl,
            @Value("${CANONICAL_SATELLITE_URL:http://127.0.0.1:24255}") String canonicalSatelliteUrl) {
        this.jdbcTemplate = jdbcTemplate;
        this.redisConnectionFactory = redisConnectionFactory;
        this.s3ClientProvider = s3ClientProvider;
        this.algorithmsConfig = algorithmsConfig;
        this.objectMapper = objectMapper;
        this.minioBucket = minioBucket;
        this.geoserverBaseUrl = trimTrailingSlash(geoserverBaseUrl);
        this.geoserverUser = geoserverUser;
        this.geoserverCredential = geoserverCredential;
        this.canonicalCultivationUrl = trimTrailingSlash(canonicalCultivationUrl);
        this.canonicalRgbUrl = trimTrailingSlash(canonicalRgbUrl);
        this.canonicalUavUrl = trimTrailingSlash(canonicalUavUrl);
        this.canonicalSatelliteUrl = trimTrailingSlash(canonicalSatelliteUrl);
        this.httpClient = HttpClient.newBuilder().connectTimeout(HTTP_TIMEOUT).build();
    }

    public Map<String, Object> getSummary(boolean forceRefresh) {
        CachedSummary current = cachedSummary;
        Instant now = Instant.now();
        if (!forceRefresh && current != null && Duration.between(current.createdAt(), now).compareTo(CACHE_TTL) < 0) {
            return current.payload();
        }
        synchronized (this) {
            current = cachedSummary;
            now = Instant.now();
            if (!forceRefresh && current != null && Duration.between(current.createdAt(), now).compareTo(CACHE_TTL) < 0) {
                return current.payload();
            }
            Map<String, Object> payload = buildSummary(now);
            cachedSummary = new CachedSummary(now, payload);
            return payload;
        }
    }

    private Map<String, Object> buildSummary(Instant checkedAt) {
        Map<String, Object> taskSummary = queryTaskSummary();
        List<Map<String, Object>> taskTrend = queryTaskTrend();
        EventQueryResult recentEventResult = queryRecentEvents();
        Map<String, Object> postgres = probePostgres();
        Map<String, Object> redis = probeRedis();
        Map<String, Object> minio = probeMinio();
        Map<String, Object> geoserver = probeGeoServer();
        List<Map<String, Object>> services = buildServiceHealth(postgres, redis, minio, geoserver, checkedAt);

        long checkedServices = services.stream().filter(service -> Boolean.TRUE.equals(service.get("checked"))).count();
        long healthyServices = services.stream()
                .filter(service -> Boolean.TRUE.equals(service.get("checked")))
                .filter(service -> "HEALTHY".equals(service.get("status")))
                .count();
        long degradedServices = services.stream().filter(service -> "DEGRADED".equals(service.get("status"))).count();
        long downServices = services.stream().filter(service -> "DOWN".equals(service.get("status"))).count();
        long unknownServices = services.stream()
                .filter(service -> Boolean.TRUE.equals(service.get("checked")))
                .filter(service -> "UNKNOWN".equals(service.get("status")))
                .count();
        long externalUnprobedServices = services.stream()
                .filter(service -> !Boolean.TRUE.equals(service.get("checked")))
                .filter(service -> "EXTERNAL_UNPROBED".equals(service.get("probeMode")))
                .count();

        Map<String, Object> healthSummary = new LinkedHashMap<>();
        healthSummary.put("checked", checkedServices);
        healthSummary.put("healthy", healthyServices);
        healthSummary.put("degraded", degradedServices);
        healthSummary.put("down", downServices);
        healthSummary.put("abnormal", degradedServices + downServices);
        healthSummary.put("unknown", unknownServices);
        healthSummary.put("externalUnprobed", externalUnprobedServices);

        Map<String, Object> dataStorage = new LinkedHashMap<>();
        dataStorage.put("postgres", postgres);
        dataStorage.put("redis", redis);
        dataStorage.put("minio", minio);
        dataStorage.put("geoserver", geoserver);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("generatedAt", checkedAt.toString());
        result.put("refreshAfterSeconds", CACHE_TTL.toSeconds());
        result.put("healthSummary", healthSummary);
        result.put("taskSummary", taskSummary);
        result.put("taskTrendAvailable", !taskTrend.isEmpty());
        result.put("taskTrend", taskTrend);
        result.put("services", services);
        result.put("dataStorage", dataStorage);
        result.put("recentEventsAvailable", recentEventResult.available());
        result.put("recentEvents", recentEventResult.events());
        return result;
    }

    private Map<String, Object> queryTaskSummary() {
        String sql = """
                WITH tasks AS (
                    SELECT create_time, status
                    FROM public.tb_planting_plan
                    WHERE COALESCE(test_only, false) = false
                    UNION ALL
                    SELECT create_time, status
                    FROM public.busi_prescription_task
                    WHERE COALESCE(test_only, false) = false
                )
                SELECT
                    LOWER(COALESCE(NULLIF(BTRIM(status), ''), 'unknown')) AS status,
                    COUNT(*) FILTER (WHERE create_time >= CURRENT_DATE) AS today_count,
                    COUNT(*) FILTER (WHERE create_time >= NOW() - INTERVAL '24 hours') AS last_24h_count
                FROM tasks
                WHERE create_time >= NOW() - INTERVAL '24 hours' OR create_time >= CURRENT_DATE
                GROUP BY LOWER(COALESCE(NULLIF(BTRIM(status), ''), 'unknown'))
                ORDER BY status
                """;
        try {
            List<Map<String, Object>> rows = jdbcTemplate.queryForList(sql);
            Map<String, Long> todayStatusCounts = new LinkedHashMap<>();
            long todayTotal = 0L;
            long todaySuccess = 0L;
            long todayFailed = 0L;
            long todayRunning = 0L;
            long todayPending = 0L;
            long todayCancelled = 0L;
            long todayTimeout = 0L;
            long todayOther = 0L;
            long last24hTotal = 0L;
            long last24hSuccess = 0L;
            long last24hFailed = 0L;

            for (Map<String, Object> row : rows) {
                String status = String.valueOf(row.get("status"));
                long todayCount = longValue(row.get("today_count"));
                long last24hCount = longValue(row.get("last_24h_count"));
                if (todayCount > 0) {
                    todayStatusCounts.put(status, todayCount);
                }
                todayTotal += todayCount;
                last24hTotal += last24hCount;
                switch (status) {
                    case "success" -> {
                        todaySuccess += todayCount;
                        last24hSuccess += last24hCount;
                    }
                    case "failed" -> {
                        todayFailed += todayCount;
                        last24hFailed += last24hCount;
                    }
                    case "running" -> todayRunning += todayCount;
                    case "draft", "pending", "queued", "waiting" -> todayPending += todayCount;
                    case "cancelled", "canceled" -> todayCancelled += todayCount;
                    case "timeout", "timed_out" -> todayTimeout += todayCount;
                    default -> todayOther += todayCount;
                }
            }

            long todayStatusSum = todaySuccess + todayFailed + todayRunning + todayPending
                    + todayCancelled + todayTimeout + todayOther;
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("available", true);
            result.put("todayTotal", todayTotal);
            result.put("todaySuccess", todaySuccess);
            result.put("todayFailed", todayFailed);
            result.put("todayRunning", todayRunning);
            result.put("todayPending", todayPending);
            result.put("todayCancelled", todayCancelled);
            result.put("todayTimeout", todayTimeout);
            result.put("todayOther", todayOther);
            result.put("todayStatusSum", todayStatusSum);
            result.put("todayStatusCounts", todayStatusCounts);
            result.put("last24hTotal", last24hTotal);
            result.put("last24hSuccess", last24hSuccess);
            result.put("last24hFailed", last24hFailed);
            result.put("successRate24h", last24hTotal == 0 ? null : Math.round(last24hSuccess * 1000.0 / last24hTotal) / 10.0);
            return result;
        } catch (Exception exception) {
            Map<String, Object> unavailable = new LinkedHashMap<>();
            unavailable.put("available", false);
            unavailable.put("reason", "任务统计暂不可获取");
            return unavailable;
        }
    }

    private List<Map<String, Object>> queryTaskTrend() {
        String sql = """
                WITH days AS (
                    SELECT generate_series(CURRENT_DATE - INTERVAL '6 days', CURRENT_DATE, INTERVAL '1 day')::date AS day
                ), tasks AS (
                    SELECT create_time::date AS day, 'cultivation'::text AS algorithm, status
                    FROM public.tb_planting_plan
                    WHERE COALESCE(test_only, false) = false
                      AND create_time >= CURRENT_DATE - INTERVAL '6 days'
                    UNION ALL
                    SELECT create_time::date,
                           CASE algorithm_mode WHEN 'uav_multispectral' THEN 'multispectral' ELSE algorithm_mode END,
                           status
                    FROM public.busi_prescription_task
                    WHERE COALESCE(test_only, false) = false
                      AND create_time >= CURRENT_DATE - INTERVAL '6 days'
                )
                SELECT TO_CHAR(days.day, 'MM-DD') AS date,
                       COUNT(tasks.status) AS total,
                       COUNT(*) FILTER (WHERE tasks.status = 'success') AS success,
                       COUNT(*) FILTER (WHERE tasks.status = 'failed') AS failed,
                       COUNT(*) FILTER (WHERE tasks.status = 'running') AS running,
                       COUNT(*) FILTER (WHERE tasks.algorithm = 'cultivation') AS cultivation,
                       COUNT(*) FILTER (WHERE tasks.algorithm = 'rgb') AS rgb,
                       COUNT(*) FILTER (WHERE tasks.algorithm = 'multispectral') AS multispectral,
                       COUNT(*) FILTER (WHERE tasks.algorithm = 'satellite') AS satellite
                FROM days
                LEFT JOIN tasks ON tasks.day = days.day
                GROUP BY days.day
                ORDER BY days.day
                """;
        try {
            return jdbcTemplate.query(sql, (rs, rowNum) -> {
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("date", rs.getString("date"));
                row.put("total", rs.getLong("total"));
                row.put("success", rs.getLong("success"));
                row.put("failed", rs.getLong("failed"));
                row.put("running", rs.getLong("running"));
                row.put("cultivation", rs.getLong("cultivation"));
                row.put("rgb", rs.getLong("rgb"));
                row.put("multispectral", rs.getLong("multispectral"));
                row.put("satellite", rs.getLong("satellite"));
                return row;
            });
        } catch (Exception exception) {
            return List.of();
        }
    }

    private EventQueryResult queryRecentEvents() {
        String sql = """
                SELECT event_time, module, event, status, reference_id, detail
                FROM (
                    SELECT COALESCE(update_time, create_time) AS event_time,
                           'cultivation'::text AS module,
                           '栽培任务失败'::text AS event,
                           'FAILED'::text AS status,
                           id::text AS reference_id,
                           '算法任务执行失败'::text AS detail
                    FROM public.tb_planting_plan
                    WHERE COALESCE(test_only, false) = false
                      AND status = 'failed'
                      AND COALESCE(update_time, create_time) >= NOW() - INTERVAL '24 hours'
                    UNION ALL
                    SELECT COALESCE(update_time, create_time),
                           CASE algorithm_mode WHEN 'uav_multispectral' THEN 'multispectral' ELSE algorithm_mode END,
                           '处方任务失败', 'FAILED', id::text, '处方任务执行失败'
                    FROM public.busi_prescription_task
                    WHERE COALESCE(test_only, false) = false
                      AND status = 'failed'
                      AND COALESCE(update_time, create_time) >= NOW() - INTERVAL '24 hours'
                    UNION ALL
                    SELECT COALESCE(mp.updated_time, mp.created_time),
                           'geoserver', '地图图层不可用', 'FAILED', mp.publish_id::text,
                           CASE COALESCE(mp.publish_state->>'status', mp.publish_state->>'state')
                               WHEN 'source_missing' THEN '源产物缺失，无法重建图层'
                               WHEN 'layer_missing' THEN 'GeoServer 图层引用已失效'
                               ELSE '地图发布失败'
                           END
                    FROM public.busi_map_publish mp
                    WHERE COALESCE(mp.publish_state->>'status', mp.publish_state->>'state') IN ('failed', 'layer_missing', 'source_missing')
                      AND COALESCE(mp.updated_time, mp.created_time) >= NOW() - INTERVAL '24 hours'
                ) events
                ORDER BY event_time DESC
                LIMIT 8
                """;
        try {
            List<Map<String, Object>> events = jdbcTemplate.query(sql, (rs, rowNum) -> {
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("time", rs.getTimestamp("event_time").toInstant().toString());
                row.put("module", rs.getString("module"));
                row.put("event", rs.getString("event"));
                row.put("status", rs.getString("status"));
                row.put("referenceId", rs.getString("reference_id"));
                row.put("detail", rs.getString("detail"));
                return row;
            });
            return new EventQueryResult(true, events);
        } catch (Exception exception) {
            return new EventQueryResult(false, List.of());
        }
    }

    private Map<String, Object> probePostgres() {
        long started = System.nanoTime();
        try {
            Map<String, Object> row = jdbcTemplate.queryForMap("""
                    SELECT pg_database_size(current_database()) AS size_bytes,
                           COUNT(*) FILTER (WHERE state = 'active') AS active_connections
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                    """);
            return storageStatus("HEALTHY", elapsedMillis(started), "数据库连接正常",
                    Map.of("sizeBytes", longValue(row.get("size_bytes")),
                           "activeConnections", longValue(row.get("active_connections"))));
        } catch (Exception exception) {
            return storageStatus("DOWN", elapsedMillis(started), "数据库连接失败", Map.of());
        }
    }

    private Map<String, Object> probeRedis() {
        long started = System.nanoTime();
        RedisConnection connection = null;
        try {
            connection = redisConnectionFactory.getConnection();
            String pong = connection.ping();
            Long keyCount = connection.dbSize();
            Properties memoryInfo = connection.info("memory");
            long usedMemory = memoryInfo == null ? 0L : parseLong(memoryInfo.getProperty("used_memory"));
            String status = "PONG".equalsIgnoreCase(pong) ? "HEALTHY" : "DEGRADED";
            return storageStatus(status, elapsedMillis(started), "HEALTHY".equals(status) ? "Redis 响应正常" : "Redis 响应异常",
                    Map.of("keyCount", keyCount == null ? 0L : keyCount, "usedMemoryBytes", usedMemory));
        } catch (Exception exception) {
            return storageStatus("DOWN", elapsedMillis(started), "Redis 连接失败", Map.of());
        } finally {
            if (connection != null) {
                connection.close();
            }
        }
    }

    private Map<String, Object> probeMinio() {
        long started = System.nanoTime();
        try {
            S3Client client = s3ClientProvider.getIfAvailable();
            if (client == null || !StringUtils.hasText(minioBucket)) {
                return storageStatus("UNKNOWN", elapsedMillis(started), "MinIO 客户端未配置", Map.of());
            }
            client.headBucket(HeadBucketRequest.builder().bucket(minioBucket).build());
            ListObjectsV2Response response = client.listObjectsV2(ListObjectsV2Request.builder()
                    .bucket(minioBucket)
                    .maxKeys(MINIO_OBJECT_SAMPLE_LIMIT)
                    .build());
            boolean truncated = Boolean.TRUE.equals(response.isTruncated());
            Map<String, Object> metrics = new LinkedHashMap<>();
            metrics.put("objectCount", response.keyCount());
            metrics.put("objectCountExact", !truncated);
            metrics.put("sampleLimit", MINIO_OBJECT_SAMPLE_LIMIT);
            return storageStatus("HEALTHY", elapsedMillis(started), "对象存储桶可访问", metrics);
        } catch (Exception exception) {
            return storageStatus("DOWN", elapsedMillis(started), "MinIO 访问失败", Map.of());
        }
    }

    private Map<String, Object> probeGeoServer() {
        long started = System.nanoTime();
        Map<String, Object> metrics = new LinkedHashMap<>();
        metrics.put("unavailableReferences", queryUnavailableLayerReferences());
        if (!StringUtils.hasText(geoserverCredential)) {
            return storageStatus("UNKNOWN", elapsedMillis(started), "GeoServer 本地凭据未注入", metrics);
        }
        try {
            String url = geoserverBaseUrl + "/rest/workspaces/rice_algorithm_server/layers.json";
            String credentials = geoserverUser + ":" + geoserverCredential;
            HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                    .timeout(HTTP_TIMEOUT)
                    .header("Authorization", "Basic " + Base64.getEncoder().encodeToString(credentials.getBytes(StandardCharsets.UTF_8)))
                    .header("Accept", "application/json")
                    .GET()
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                return storageStatus("DOWN", elapsedMillis(started), "GeoServer REST 返回 HTTP " + response.statusCode(), metrics);
            }
            JsonNode root = objectMapper.readTree(response.body());
            JsonNode layers = root.path("layers").path("layer");
            metrics.put("businessLayerCount", layers.isArray() ? layers.size() : 0);
            return storageStatus("HEALTHY", elapsedMillis(started), "GeoServer 工作空间可访问", metrics);
        } catch (Exception exception) {
            return storageStatus("DOWN", elapsedMillis(started), "GeoServer 连接失败", metrics);
        }
    }

    private Long queryUnavailableLayerReferences() {
        try {
            return jdbcTemplate.query("""
                    SELECT COUNT(*)
                    FROM public.busi_map_publish
                    WHERE COALESCE(publish_state->>'status', publish_state->>'state') IN ('failed', 'layer_missing', 'source_missing')
                    """, resultSet -> resultSet.next() ? resultSet.getLong(1) : null);
        } catch (Exception exception) {
            log.warn("operation=GEOSERVER_UNAVAILABLE_REFERENCE_COUNT outcome=FAILED errorClass={}",
                    exception.getClass().getSimpleName());
            return null;
        }
    }

    private List<Map<String, Object>> buildServiceHealth(
            Map<String, Object> postgres,
            Map<String, Object> redis,
            Map<String, Object> minio,
            Map<String, Object> geoserver,
            Instant checkedAt) {
        List<Map<String, Object>> services = new ArrayList<>();
        services.add(service("Spring Backend", "backend", "HEALTHY", 0L, true, "运维聚合接口响应正常", checkedAt));
        services.add(probeHttpService("Algorithm Adapter", "algorithm-adapter", algorithmsConfig.getBaseUrl() + "/system/ready", checkedAt));
        services.add(probeHttpService("Cultivation", "cultivation", canonicalCultivationUrl + "/api/health", checkedAt));
        services.add(probeHttpService("RGB", "rgb", canonicalRgbUrl + "/api/health", checkedAt));
        services.add(probeHttpService("Multispectral", "multispectral", canonicalUavUrl + "/api/health", checkedAt));
        services.add(probeHttpService("Satellite", "satellite", canonicalSatelliteUrl + "/api/health", checkedAt));
        services.add(serviceFromStorage("PostgreSQL", "postgres", postgres, checkedAt));
        services.add(serviceFromStorage("Redis", "redis", redis, checkedAt));
        services.add(serviceFromStorage("MinIO", "minio", minio, checkedAt));
        services.add(serviceFromStorage("GeoServer", "geoserver", geoserver, checkedAt));
        services.add(service("TianDiTu", "tianditu", "UNKNOWN", null, false, "外部服务，Dashboard 不主动探测以避免消耗配额", checkedAt));
        services.add(service("OpenWeather", "openweather", "UNKNOWN", null, false, "外部服务，Dashboard 不主动探测以避免消耗配额", checkedAt));
        return services;
    }

    private Map<String, Object> probeHttpService(String name, String key, String url, Instant checkedAt) {
        long started = System.nanoTime();
        try {
            HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                    .timeout(HTTP_TIMEOUT)
                    .header("Accept", "application/json")
                    .GET()
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                return serviceWithError(name, key, "DOWN", elapsedMillis(started),
                        "健康检查返回 HTTP " + response.statusCode(), "HTTP_STATUS", checkedAt);
            }
            HealthEnvelope envelope = parseHealthEnvelope(response.body());
            if (!envelope.valid()) {
                return serviceWithError(name, key, "DOWN", elapsedMillis(started),
                        "健康检查响应合同无效", "BAD_PAYLOAD", checkedAt);
            }
            if (!envelope.ok()) {
                return serviceWithError(name, key, "DOWN", elapsedMillis(started),
                        "健康检查报告未就绪", "HEALTH_NOT_OK", checkedAt);
            }
            return serviceWithError(name, key, "HEALTHY", elapsedMillis(started), true,
                    "健康检查通过", null, checkedAt);
        } catch (Exception exception) {
            return serviceWithError(name, key, "DOWN", elapsedMillis(started),
                    "健康检查连接失败", classifyHttpFailure(exception), checkedAt);
        }
    }

    HealthEnvelope parseHealthEnvelope(String body) {
        try {
            JsonNode root = objectMapper.readTree(body);
            JsonNode data = root.has("data") && root.get("data").isObject() ? root.get("data") : root;
            JsonNode ok = data.get("ok");
            return new HealthEnvelope(ok != null && ok.isBoolean(), ok != null && ok.asBoolean(false));
        } catch (Exception exception) {
            return new HealthEnvelope(false, false);
        }
    }

    static String classifyHttpFailure(Throwable throwable) {
        Throwable cursor = throwable;
        while (cursor != null) {
            if (cursor instanceof HttpTimeoutException) return "HEALTH_TIMEOUT";
            if (cursor instanceof ConnectException) return "CONNECTION_REFUSED";
            cursor = cursor.getCause();
        }
        return "CONNECTION_ERROR";
    }

    private Map<String, Object> serviceFromStorage(String name, String key, Map<String, Object> storage, Instant checkedAt) {
        return service(name, key, String.valueOf(storage.get("status")), longValueOrNull(storage.get("latencyMs")), true,
                String.valueOf(storage.get("detail")), checkedAt);
    }

    private Map<String, Object> service(
            String name, String key, String status, Long latencyMs, boolean checked, String detail, Instant checkedAt) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("name", name);
        result.put("key", key);
        result.put("status", status);
        result.put("latencyMs", latencyMs);
        result.put("checked", checked);
        result.put("probeMode", checked ? "ACTIVE" : "EXTERNAL_UNPROBED");
        result.put("lastCheck", checkedAt.toString());
        result.put("detail", detail);
        return result;
    }

    private Map<String, Object> serviceWithError(
            String name, String key, String status, long latencyMs, String detail,
            String errorClass, Instant checkedAt) {
        return serviceWithError(name, key, status, latencyMs, true, detail, errorClass, checkedAt);
    }

    private Map<String, Object> serviceWithError(
            String name, String key, String status, long latencyMs, boolean checked,
            String detail, String errorClass, Instant checkedAt) {
        Map<String, Object> result = service(name, key, status, latencyMs, checked, detail, checkedAt);
        result.put("errorClass", errorClass);
        return result;
    }

    private Map<String, Object> storageStatus(
            String status, long latencyMs, String detail, Map<String, Object> metrics) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("status", status);
        result.put("latencyMs", latencyMs);
        result.put("detail", detail);
        result.putAll(metrics);
        return result;
    }

    private static long elapsedMillis(long started) {
        return Math.max(0L, (System.nanoTime() - started) / 1_000_000L);
    }

    private static long longValue(Object value) {
        return value instanceof Number number ? number.longValue() : parseLong(String.valueOf(value));
    }

    private static Long longValueOrNull(Object value) {
        return value == null ? null : longValue(value);
    }

    private static long parseLong(String value) {
        try {
            return Long.parseLong(value);
        } catch (Exception ignored) {
            return 0L;
        }
    }

    private static String trimTrailingSlash(String value) {
        if (value == null) {
            return "";
        }
        String result = value.trim();
        while (result.endsWith("/")) {
            result = result.substring(0, result.length() - 1);
        }
        return result;
    }

    private record CachedSummary(Instant createdAt, Map<String, Object> payload) {
    }

    private record EventQueryResult(boolean available, List<Map<String, Object>> events) {
    }

    record HealthEnvelope(boolean valid, boolean ok) {
    }
}
