package com.smartrice.gis.config;

import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnClass;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.client.config.ClientOverrideConfiguration;
import software.amazon.awssdk.http.SdkHttpClient;
import software.amazon.awssdk.http.apache.ApacheHttpClient;
import software.amazon.awssdk.http.async.SdkAsyncHttpClient;
import software.amazon.awssdk.http.nio.netty.NettyNioAsyncHttpClient;
import software.amazon.awssdk.http.urlconnection.UrlConnectionHttpClient;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3AsyncClient;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.BucketAlreadyExistsException;
import software.amazon.awssdk.services.s3.model.BucketAlreadyOwnedByYouException;
import software.amazon.awssdk.services.s3.model.CreateBucketRequest;
import software.amazon.awssdk.services.s3.model.NoSuchBucketException;
import software.amazon.awssdk.services.s3.model.S3Exception;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;

import java.net.URI;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;

/**
 * RustFS / AWS S3 客户端配置
 * 兼容 S3 API：RustFS、MinIO、阿里云 OSS、腾讯云 COS 等
 */
@Slf4j
@Configuration
@ConditionalOnClass(S3Client.class)
@ConditionalOnProperty(
        value = "rust-fs.enable",
        havingValue = "true"
)
@Data
public class AwsS3Config {

    @Data
    @Component
    @ConfigurationProperties(prefix = "rust-fs.client")
    static class RustFsConfigProperties {
        /**
         * 是否启用
         */
        private Boolean enable;

        /**
         * 服务地址：http://ip:9000
         */
        private String endpoint;

        /**
         * 存储桶名称
         */
        private String bucketName;

        /**
         * Access Key
         */
        private String accessKey;

        /**
         * Secret Key
         */
        private String secretKey;

        /** TCP connection deadline. */
        private int connectTimeoutMs = 5_000;

        /** Pool acquisition deadline. */
        private int acquisitionTimeoutMs = 10_000;

        /** Per socket read/write inactivity deadline. */
        private int socketTimeoutMs = 300_000;

        /** Complete SDK operation deadline, including bounded SDK retries. */
        private int apiCallTimeoutMs = 1_800_000;

        /** One SDK attempt deadline. */
        private int apiCallAttemptTimeoutMs = 600_000;
    }

    private final RustFsConfigProperties properties;

    public AwsS3Config(RustFsConfigProperties properties) {
        this.properties = properties;
    }

    //HTTP 客户端交给 Spring 管理（自动关闭）
    @Bean(name = "sdkApacheHttpClient", destroyMethod = "close")
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "false", matchIfMissing = true)
    public SdkHttpClient getSdkApacheHttpClient() {
        return ApacheHttpClient.builder()
                .maxConnections(100)
                .connectionTimeout(Duration.ofMillis(Math.max(1_000, properties.getConnectTimeoutMs())))
                .connectionAcquisitionTimeout(Duration.ofMillis(Math.max(1_000, properties.getAcquisitionTimeoutMs())))
                .socketTimeout(Duration.ofMillis(Math.max(1_000, properties.getSocketTimeoutMs())))
                .build();
    }

    @Bean(name = "sdkUrlConnectionHttpClient", destroyMethod = "close")
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "false", matchIfMissing = true)
    public SdkHttpClient getSDKUrlConnectionHttpClient() {
        return UrlConnectionHttpClient.builder()
                .connectionTimeout(Duration.ofMillis(Math.max(1_000, properties.getConnectTimeoutMs())))
                .socketTimeout(Duration.ofMillis(Math.max(1_000, properties.getSocketTimeoutMs())))
                .build();
    }

    /**
     * 构建 S3 客户端（RustFS 专用）,
     * S3Client 交给 Spring 管理（自动关闭）
     */
    @Bean(destroyMethod = "close")
    @Primary
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "false", matchIfMissing = true)
    public S3Client s3Client() {
        log.info("✅ 启用【同步】S3 客户端(Apache)");
        log.info("初始化 RustFS S3 客户端：endpoint={}, bucket={}",
                properties.getEndpoint(), properties.getBucketName());

        // 1. 创建 S3 客户端
        S3Client s3Client = S3Client.builder()
                .endpointOverride(URI.create(properties.getEndpoint()))
                // RustFS/MinIO endpoints are commonly not addressable through
                // bucket subdomains inside the deployment network. Keep the
                // endpoint host and put the bucket in the request path.
                .forcePathStyle(true)
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                                properties.getAccessKey(),
                                properties.getSecretKey()
                        )
                ))
                .region(Region.US_EAST_1) // RustFS 不校验，必须填
                .overrideConfiguration(clientTimeouts())
                //使用ApacheHttpClient自定义http-client客户端
                .httpClient(
                        getSdkApacheHttpClient()
                        //getSdkApacheHttpClient()
                )
                .build();

        // 2. 创建桶（不存在则创建）
        createBucketIfNotExists(s3Client);

        return s3Client;
    }

    @Bean(name = "sdkNettyNioAsyncHttpClient", destroyMethod = "close")
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "true")
    public SdkAsyncHttpClient getSDKNettyNioAsyncHttpClient() {
        return NettyNioAsyncHttpClient.builder()
                .connectionTimeout(Duration.ofMillis(Math.max(1_000, properties.getConnectTimeoutMs())))
                .connectionAcquisitionTimeout(Duration.ofMillis(Math.max(1_000, properties.getAcquisitionTimeoutMs())))
                .readTimeout(Duration.ofMillis(Math.max(1_000, properties.getSocketTimeoutMs())))
                .writeTimeout(Duration.ofMillis(Math.max(1_000, properties.getSocketTimeoutMs())))
                .maxConcurrency(100)
                .tlsNegotiationTimeout(Duration.ofMillis(3_500))
                .build();
    }

    @Bean(name = "s3AsyncUploadExecutor", destroyMethod = "shutdown")
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "true")
    public ExecutorService s3AsyncUploadExecutor() {
        return Executors.newFixedThreadPool(Runtime.getRuntime().availableProcessors());
    }

    @Bean(destroyMethod = "close")
    public S3Presigner s3Presigner() {
        return S3Presigner.builder()
                .endpointOverride(URI.create(properties.getEndpoint()))
                .serviceConfiguration(S3Configuration.builder()
                        .pathStyleAccessEnabled(true)
                        .build())
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                                properties.getAccessKey(),
                                properties.getSecretKey()
                        )
                ))
                .region(Region.US_EAST_1)
                .build();
    }

    @Bean(destroyMethod = "close")
    @Primary
    @ConditionalOnProperty(value = "rust-fs.client.async", havingValue = "true")
    public S3AsyncClient s3AsyncClient() {
        log.info("✅ 启用【异步】S3 客户端(Netty)");
        log.info("初始化 RustFS S3 异步客户端：endpoint={}, bucket={}",
                properties.getEndpoint(), properties.getBucketName());

        // 1. 创建 S3 异步客户端
        S3AsyncClient s3AsyncClient = S3AsyncClient.builder()
                .endpointOverride(URI.create(properties.getEndpoint()))
                .forcePathStyle(true)
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                                properties.getAccessKey(),
                                properties.getSecretKey()
                        )
                ))
                .region(Region.US_EAST_1) // RustFS 不校验，必须填
                .overrideConfiguration(clientTimeouts())
                //使用NettyNioAsyncHttpClient自定义http-client客户端
                .httpClient(getSDKNettyNioAsyncHttpClient())
                .build();

        // 2. 创建桶（不存在则创建）
        createBucketIfNotExists(s3AsyncClient);

        return s3AsyncClient;
    }

    private ClientOverrideConfiguration clientTimeouts() {
        int attemptMs = Math.max(1_000, properties.getApiCallAttemptTimeoutMs());
        int totalMs = Math.max(attemptMs, properties.getApiCallTimeoutMs());
        return ClientOverrideConfiguration.builder()
                .apiCallAttemptTimeout(Duration.ofMillis(attemptMs))
                .apiCallTimeout(Duration.ofMillis(totalMs))
                .build();
    }

    /**
     * 桶不存在则创建（headBucket 优先）。
     * <p>
     * 生产环境桶由 minio-init 以 root 预置，应用账号按最小权限通常只授 s3:ListBucket
     * 而无 s3:CreateBucket。若直接盲调 createBucket，对已存在的桶会被 MinIO 以 403
     * AccessDenied 拒绝，触发无意义的 30s 重试后 FAILED。正确做法是先 headBucket 判断
     * 桶是否存在（仅需 ListBucket），存在直接跳过；只有确认不存在才 createBucket。
     * <p>
     * createBucket 仍带指数退避重试（覆盖 MinIO 启动窗口竞态）。
     */
    private static final int ENSURE_BUCKET_MAX_ATTEMPTS = 5;
    private static final long ENSURE_BUCKET_INITIAL_DELAY_MS = 2_000L;

    private void createBucketIfNotExists(S3Client s3Client) {
        String bucketName = properties.getBucketName();
        if (bucketExists(s3Client, bucketName)) {
            log.info("RustFS::桶 {} 已存在，跳过创建", bucketName);
            return;
        }
        for (int attempt = 1; attempt <= ENSURE_BUCKET_MAX_ATTEMPTS; attempt++) {
            try {
                s3Client.createBucket(CreateBucketRequest.builder()
                        .bucket(bucketName)
                        .build());
                log.info("RustFS::桶 {} 已创建", bucketName);
                return;
            } catch (BucketAlreadyExistsException | BucketAlreadyOwnedByYouException e) {
                // 桶已存在：同名已创建，或当前凭证已拥有该桶（MinIO/S3 返回 409）
                log.info("RustFS::桶 {} 已存在，跳过创建", bucketName);
                return;
            } catch (Exception e) {
                boolean lastAttempt = attempt == ENSURE_BUCKET_MAX_ATTEMPTS;
                if (lastAttempt) {
                    log.error("storageOperation=ENSURE_BUCKET outcome=FAILED bucket={} errorClass={} attempts={}",
                            bucketName, e.getClass().getSimpleName(), attempt);
                    return;
                }
                long delayMs = ENSURE_BUCKET_INITIAL_DELAY_MS * (1L << (attempt - 1));
                log.warn("storageOperation=ENSURE_BUCKET outcome=RETRY bucket={} attempt={}/{} errorClass={} retryInMs={}",
                        bucketName, attempt, ENSURE_BUCKET_MAX_ATTEMPTS, e.getClass().getSimpleName(), delayMs);
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }
    }

    /**
     * headBucket 判断桶是否存在：200 → 存在；404（NoSuchBucket）→ 不存在；
     * 其余异常（缺 ListBucket 权限/网络抖动）按"不确定"回落 createBucket，由重试逻辑兜底。
     */
    private boolean bucketExists(S3Client s3Client, String bucketName) {
        try {
            s3Client.headBucket(b -> b.bucket(bucketName));
            return true;
        } catch (NoSuchBucketException e) {
            return false;
        } catch (S3Exception e) {
            log.warn("storageOperation=HEAD_BUCKET outcome=DEGRADED bucket={} statusCode={} message={}",
                    bucketName, e.statusCode(), e.getMessage());
            return false;
        } catch (Exception e) {
            log.warn("storageOperation=HEAD_BUCKET outcome=DEGRADED bucket={} errorClass={}",
                    bucketName, e.getClass().getSimpleName());
            return false;
        }
    }

    // ====================== 异步创建桶
    private void createBucketIfNotExists(S3AsyncClient client) {
        String bucket = properties.getBucketName();
        if (bucketExists(client, bucket)) {
            log.info("异步桶已存在，跳过创建：{}", bucket);
            return;
        }
        for (int attempt = 1; attempt <= ENSURE_BUCKET_MAX_ATTEMPTS; attempt++) {
            try {
                client.createBucket(CreateBucketRequest.builder().bucket(bucket).build()).get();
                log.info("异步桶创建成功：{}", bucket);
                return;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                log.error("storageOperation=ENSURE_BUCKET_ASYNC outcome=INTERRUPTED bucket={} errorClass={}",
                        bucket, e.getClass().getSimpleName());
                return;
            } catch (ExecutionException e) {
                Throwable cause = e.getCause();
                if (cause instanceof BucketAlreadyExistsException || cause instanceof BucketAlreadyOwnedByYouException) {
                    log.info("异步桶已存在，跳过创建：{}", bucket);
                    return;
                }
                boolean lastAttempt = attempt == ENSURE_BUCKET_MAX_ATTEMPTS;
                if (lastAttempt) {
                    log.error("storageOperation=ENSURE_BUCKET_ASYNC outcome=FAILED bucket={} errorClass={} attempts={}",
                            bucket, e.getClass().getSimpleName(), attempt);
                    return;
                }
                long delayMs = ENSURE_BUCKET_INITIAL_DELAY_MS * (1L << (attempt - 1));
                log.warn("storageOperation=ENSURE_BUCKET_ASYNC outcome=RETRY bucket={} attempt={}/{} errorClass={} retryInMs={}",
                        bucket, attempt, ENSURE_BUCKET_MAX_ATTEMPTS, e.getClass().getSimpleName(), delayMs);
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }
    }

    private boolean bucketExists(S3AsyncClient client, String bucket) {
        try {
            client.headBucket(b -> b.bucket(bucket)).get();
            return true;
        } catch (ExecutionException e) {
            if (e.getCause() instanceof NoSuchBucketException) {
                return false;
            }
            log.warn("storageOperation=HEAD_BUCKET_ASYNC outcome=DEGRADED bucket={} errorClass={}",
                    bucket, e.getCause() == null ? e.getClass().getSimpleName() : e.getCause().getClass().getSimpleName());
            return false;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } catch (Exception e) {
            log.warn("storageOperation=HEAD_BUCKET_ASYNC outcome=DEGRADED bucket={} errorClass={}",
                    bucket, e.getClass().getSimpleName());
            return false;
        }
    }

}
