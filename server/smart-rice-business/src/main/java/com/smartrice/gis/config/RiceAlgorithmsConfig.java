package com.smartrice.gis.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import io.netty.channel.ChannelOption;

import java.time.Duration;

import jakarta.annotation.PostConstruct;

/**
 * rice-algorithms-server 统一配置根节点。
 * <pre>
 * rice-algorithms:
 *   base-url: http://127.0.0.1:18088
 *   upload-temp-dir: F:/data/prescription-upload   # 各算法模块共用任务工作根
 *   cultivation: { ... }
 *   prescription: { ... }
 * </pre>
 * 模块基址派生：{@code {base-url}/cultivation|/satellite|/rgb|/uav}。
 */
@Component
@ConfigurationProperties(prefix = "rice-algorithms")
@Data
public class RiceAlgorithmsConfig {

    public static final String MOUNT_CULTIVATION = "/cultivation";
    public static final String MOUNT_SATELLITE = "/satellite";
    public static final String MOUNT_RGB = "/rgb";
    public static final String MOUNT_UAV = "/uav";

    /** 统一根地址，例如 http://127.0.0.1:18088（勿带模块前缀） */
    private String baseUrl = "http://127.0.0.1:18088";

    /** 可选：各子段 api-key 为空时回落 */
    private String apiKey = "";

    /** 可选：各子段未单独配置时的默认连接超时 */
    private int connectTimeoutMs = 5000;

    /**
     * 各算法模块共用的任务工作根目录（上传影像 / 正式产物 / 临时文件）。
     * 约定：{@code {upload-temp-dir}/{taskId}/...}；目录不存在时由使用方创建。
     */
    private String uploadTempDir = "./data/prescription-upload";

    private CultivationAlgorithmConfig cultivation = new CultivationAlgorithmConfig();

    private PrescriptionAlgorithmConfig prescription = new PrescriptionAlgorithmConfig();

    @PostConstruct
    void applySharedDefaults() {
        if (!StringUtils.hasText(cultivation.getApiKey()) && StringUtils.hasText(apiKey)) {
            cultivation.setApiKey(apiKey);
        }
        if (!StringUtils.hasText(prescription.getApiKey()) && StringUtils.hasText(apiKey)) {
            prescription.setApiKey(apiKey);
        }
        if (cultivation.getConnectTimeoutMs() <= 0) {
            cultivation.setConnectTimeoutMs(connectTimeoutMs);
        }
        if (prescription.getConnectTimeoutMs() <= 0) {
            prescription.setConnectTimeoutMs(connectTimeoutMs);
        }
        // 共享盘：根节点优先；仅旧 yml 写在 prescription 下时回填根
        if (StringUtils.hasText(uploadTempDir)) {
            prescription.setUploadTempDir(uploadTempDir.trim());
        } else if (StringUtils.hasText(prescription.getUploadTempDir())) {
            this.uploadTempDir = prescription.getUploadTempDir().trim();
        }
    }

    public String cultivationBaseUrl() {
        return resolveModuleBaseUrl(MOUNT_CULTIVATION);
    }

    public String satelliteBaseUrl() {
        return resolveModuleBaseUrl(MOUNT_SATELLITE);
    }

    public String rgbBaseUrl() {
        return resolveModuleBaseUrl(MOUNT_RGB);
    }

    public String uavBaseUrl() {
        return resolveModuleBaseUrl(MOUNT_UAV);
    }

    public String resolveModuleBaseUrl(String mount) {
        String root = trimTrailingSlash(baseUrl);
        if (!StringUtils.hasText(root)) {
            throw new IllegalStateException("rice-algorithms.base-url 未配置");
        }
        String path = mount == null ? "" : mount.trim();
        if (!path.isEmpty() && !path.startsWith("/")) {
            path = "/" + path;
        }
        return root + path;
    }

    /** 供历史 {@code @Resource CultivationAlgorithmConfig} 注入 */
    @Bean
    public CultivationAlgorithmConfig cultivationAlgorithmConfig() {
        return cultivation;
    }

    /** 供历史 {@code @Resource PrescriptionAlgorithmConfig} 注入 */
    @Bean
    public PrescriptionAlgorithmConfig prescriptionAlgorithmConfig() {
        return prescription;
    }

    @Bean("cultivationAlgorithmWebClient")
    public WebClient cultivationAlgorithmWebClient() {
        return buildWebClient(cultivationBaseUrl(), cultivation.getApiKey(), 16 * 1024 * 1024,
                cultivation.getConnectTimeoutMs(), cultivation.getReadTimeoutMs());
    }

    @Bean("prescriptionSatelliteWebClient")
    public WebClient prescriptionSatelliteWebClient() {
        return buildWebClient(satelliteBaseUrl(), prescription.getApiKey(), 32 * 1024 * 1024);
    }

    @Bean("prescriptionRgbWebClient")
    public WebClient prescriptionRgbWebClient() {
        return buildWebClient(rgbBaseUrl(), prescription.getApiKey(), 32 * 1024 * 1024);
    }

    @Bean("prescriptionUavWebClient")
    public WebClient prescriptionUavWebClient() {
        return buildWebClient(uavBaseUrl(), prescription.getApiKey(), 32 * 1024 * 1024);
    }

    private static WebClient buildWebClient(String moduleBaseUrl, String moduleApiKey, int maxInMemoryBytes) {
        return buildWebClient(moduleBaseUrl, moduleApiKey, maxInMemoryBytes, 5000, 300000);
    }

    private static WebClient buildWebClient(String moduleBaseUrl, String moduleApiKey, int maxInMemoryBytes,
                                            int connectTimeoutMs, int readTimeoutMs) {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, Math.max(1000, connectTimeoutMs))
                .responseTimeout(Duration.ofMillis(Math.max(1000, readTimeoutMs)));
        WebClient.Builder builder = WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .baseUrl(moduleBaseUrl)
                .defaultHeader(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
                .codecs(configurer -> configurer.defaultCodecs().maxInMemorySize(maxInMemoryBytes));
        if (StringUtils.hasText(moduleApiKey)) {
            builder.defaultHeader("X-API-Key", moduleApiKey);
        }
        return builder.build();
    }

    private static String trimTrailingSlash(String url) {
        if (url == null) {
            return "";
        }
        String trimmed = url.trim();
        while (trimmed.endsWith("/")) {
            trimmed = trimmed.substring(0, trimmed.length() - 1);
        }
        return trimmed;
    }
}
