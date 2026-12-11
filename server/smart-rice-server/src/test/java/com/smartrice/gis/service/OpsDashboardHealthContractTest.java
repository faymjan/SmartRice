package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.RiceAlgorithmsConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import software.amazon.awssdk.services.s3.S3Client;

import java.net.ConnectException;
import java.net.http.HttpTimeoutException;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;

class OpsDashboardHealthContractTest {
    private OpsDashboardService service() {
        @SuppressWarnings("unchecked")
        ObjectProvider<S3Client> provider = mock(ObjectProvider.class);
        return new OpsDashboardService(
                mock(JdbcTemplate.class), mock(RedisConnectionFactory.class), provider,
                mock(RiceAlgorithmsConfig.class), new ObjectMapper(), "bucket",
                "http://127.0.0.1:8080/geoserver", "app", "credential",
                "http://127.0.0.1:18001", "http://127.0.0.1:18256",
                "http://127.0.0.1:18255", "http://127.0.0.1:24255");
    }

    @Test void twoHundredWithoutBooleanOkIsBadPayload() {
        assertFalse(service().parseHealthEnvelope("{\"code\":200,\"data\":{}}").valid());
        assertFalse(service().parseHealthEnvelope("not-json").valid());
    }

    @Test void healthNotOkIsDistinctFromMalformedPayload() {
        var envelope = service().parseHealthEnvelope("{\"data\":{\"ok\":false}}");
        assertTrue(envelope.valid());
        assertFalse(envelope.ok());
    }

    @Test void timeoutAndConnectionRefusalHaveDistinctClasses() {
        assertEquals("HEALTH_TIMEOUT", OpsDashboardService.classifyHttpFailure(new HttpTimeoutException("slow")));
        assertEquals("CONNECTION_REFUSED", OpsDashboardService.classifyHttpFailure(new ConnectException("refused")));
        assertEquals("CONNECTION_ERROR", OpsDashboardService.classifyHttpFailure(new IllegalStateException("other")));
    }
}
