package com.smartrice.gis.config;

import lombok.Data;

/**
 * 栽培算法子配置（绑定 {@code rice-algorithms.cultivation}）。
 * 由 {@link RiceAlgorithmsConfig} 持有；经 {@code @Bean cultivationAlgorithmConfig} 注入业务。
 */
@Data
public class CultivationAlgorithmConfig {

    private int connectTimeoutMs = 5000;

    private int readTimeoutMs = 30000;

    private String apiKey = "";

    private int pollIntervalMs = 2000;

    /** Overall persisted-task deadline, including bounded transient dependency recovery. */
    private int pollMaxWaitMs = 900000;

    /** Backend-owned batch scan cadence; progress no longer depends on a browser being open. */
    private int batchScanIntervalMs = 2000;

    /** Bounded number of persisted running parents advanced by one scheduler pass. */
    private int batchScanLimit = 20;

    /** Maximum accepted-runtime child tasks that may be RUNNING for one parent. */
    private int childMaxConcurrency = 4;

    /** Maximum accepted attempts for one field, including the initial attempt. */
    private int childRecoveryMaxAttempts = 2;

    /** Time allowed to obtain a replacement acceptance after loss is detected. */
    private int childRecoveryDeadlineMs = 120000;

    private DefaultOptions defaultOptions = new DefaultOptions();

    @Data
    public static class DefaultOptions {
        private boolean allowNonWeatherDefaults = true;
    }
}
