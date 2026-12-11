package com.smartrice.gis.config;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CacheErrorHandlerRedactionTest {

    @Test
    void redisFailureLogsStableClassWithoutKeyOrSecretMessage() {
        Cache cache = mock(Cache.class);
        when(cache.getName()).thenReturn("farm-cache");
        CacheErrorHandler handler = new CacheErrorHandlerConfig().errorHandler();
        Logger logger = (Logger) LoggerFactory.getLogger(CacheErrorHandlerConfig.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        try {
            handler.handleCacheGetError(
                    new IllegalStateException("redis credential TEST_BEARER_TOKEN_7c22"),
                    cache,
                    "user:TEST_QUERY_TOKEN_xyz987");
            String emitted = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (left, right) -> left + "\n" + right);
            assertFalse(emitted.contains("TEST_BEARER_TOKEN_7c22"));
            assertFalse(emitted.contains("TEST_QUERY_TOKEN_xyz987"));
            assertTrue(emitted.contains("errorClass=IllegalStateException"));
            assertTrue(emitted.contains("outcome=FALLBACK_DB"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
