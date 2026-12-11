package com.smartrice.gis.config;

import lombok.extern.slf4j.Slf4j;
import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * 缓存容错配置：
 * Redis 等缓存组件超时/异常时，降级为直接执行数据库逻辑，避免接口失败。
 */
@Slf4j
@Configuration
public class CacheErrorHandlerConfig implements CachingConfigurer {

    @Bean
    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(RuntimeException exception, Cache cache, Object key) {
                log.warn("cacheOperation=GET outcome=FALLBACK_DB cache={} errorClass={}",
                        cacheName(cache), errorClass(exception));
            }

            @Override
            public void handleCachePutError(RuntimeException exception, Cache cache, Object key, Object value) {
                log.warn("cacheOperation=PUT outcome=WRITE_SKIPPED cache={} errorClass={}",
                        cacheName(cache), errorClass(exception));
            }

            @Override
            public void handleCacheEvictError(RuntimeException exception, Cache cache, Object key) {
                log.warn("cacheOperation=EVICT outcome=EVICT_SKIPPED cache={} errorClass={}",
                        cacheName(cache), errorClass(exception));
            }

            @Override
            public void handleCacheClearError(RuntimeException exception, Cache cache) {
                log.warn("cacheOperation=CLEAR outcome=CLEAR_SKIPPED cache={} errorClass={}",
                        cacheName(cache), errorClass(exception));
            }

            private String cacheName(Cache cache) {
                return cache == null ? "unknown" : cache.getName();
            }

            private String errorClass(RuntimeException exception) {
                return exception == null ? "RuntimeException" : exception.getClass().getSimpleName();
            }
        };
    }
}

