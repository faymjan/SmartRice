package com.smartrice.gis.config;

import lombok.Data;

/**
 * 施肥处方算法子配置（绑定 {@code rice-algorithms.prescription}）。
 * 由 {@link RiceAlgorithmsConfig} 持有；经 {@code @Bean prescriptionAlgorithmConfig} 注入业务。
 */
@Data
public class PrescriptionAlgorithmConfig {

    private int connectTimeoutMs = 5000;

    private int readTimeoutMs = 300000;

    private int satelliteSyncTimeoutMs = 180000;

    private String apiKey = "";

    /**
     * 任务工作根（兼容旧键）；正式配置请用 {@code rice-algorithms.upload-temp-dir}。
     * {@link com.smartrice.gis.config.RiceAlgorithmsConfig#applySharedDefaults()} 会把根节点值同步到此字段。
     */
    private String uploadTempDir = "./data/prescription-upload";

    private long uploadMaxBytes = 2L * 1024 * 1024 * 1024;

    /** 本地分片上传单片大小（默认 16MB） */
    private int chunkPartSize = 16 * 1024 * 1024;

    /** 本地分片上传会话 TTL（小时） */
    private int chunkSessionTtlHours = 24;

    private int pollIntervalMs = 2000;

    private int pollMaxWaitMs = 600000;

    private boolean timeoutScanEnabled = true;

    private int timeoutScanIntervalMs = 60000;

    /** 归档执行器：核心线程数（默认 2） */
    private int archiveCorePoolSize = 2;

    /** 归档执行器：最大线程数（默认 4） */
    private int archiveMaxPoolSize = 4;

    /** 归档执行器：队列容量（默认 200） */
    private int archiveQueueCapacity = 200;

    /** 归档自动重试上限（超过后需运维手动重试） */
    private int archiveAutoRetryMax = 3;

    /** 归档失败自动重试退避基数（毫秒），实际等待 = backoff * attempt */
    private int archiveRetryBackoffMs = 5000;

    /** 删除后异步清理扫描间隔（毫秒） */
    private int cleanupScanIntervalMs = 3000;

    /** 输入影像签名 token 的 HMAC 密钥；未配置时使用默认值（生产请配置固定值） */
    /** 输入影像预览（COG + 元数据）是否启用 */
    private boolean inputPreviewEnabled = true;

    /**
     * 调用算法侧（health / JSON / 下载）遇 503/瞬时网络失败时的最大尝试次数（含首次）。
     * 用于规避算法 PG 闲置断连后第一次探活失败、第二次已自愈的情况。
     */
    private int rgbCallMaxAttempts = 3;

    /** 重试间隔基数（毫秒），实际等待 = backoff * attempt */
    private int rgbCallRetryBackoffMs = 800;

    /** 0 表示与 pollMaxWaitMs 相同 */
    private int runningTimeoutMs = 0;

    /** COG conversion ledger deadline; must exceed ordinary large-raster conversion time. */
    private int cogRunningTimeoutMs = 1800000;

    /** Lightweight COG status endpoint deadline; independent from heavy raster work. */
    private int cogStatusTimeoutMs = 5000;

    /** Automatic re-submissions allowed when an Adapter restart loses its in-memory COG task. */
    private int cogRecoveryMaxAttempts = 1;

    public int getRunningTimeoutMs() {
        return runningTimeoutMs > 0 ? runningTimeoutMs : pollMaxWaitMs;
    }
}
