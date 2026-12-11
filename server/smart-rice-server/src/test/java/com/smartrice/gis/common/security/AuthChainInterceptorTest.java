package com.smartrice.gis.common.security;

import cn.dev33.satoken.config.SaTokenConfig;
import cn.dev33.satoken.stp.StpUtil;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.constants.RedisKeys;
import jakarta.servlet.DispatcherType;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AuthChainInterceptorTest {

    @Test
    void tokenMayComeFromHeadersButNeverFromQueryString() {
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        MockHttpServletRequest bearer = new MockHttpServletRequest();
        bearer.addHeader("Authorization", "Bearer token-a");
        assertEquals("token-a", interceptor.resolveToken(bearer));

        MockHttpServletRequest legacyHeader = new MockHttpServletRequest();
        legacyHeader.addHeader("satoken", "token-b");
        assertEquals("token-b", interceptor.resolveToken(legacyHeader));

        MockHttpServletRequest query = new MockHttpServletRequest();
        query.setParameter("satoken", "TEST_QUERY_TOKEN_xyz987");
        assertNull(interceptor.resolveToken(query));
    }

    @Test
    void latestTokenMappingTtlComesFromSaTokenConfiguration() {
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        ReflectionTestUtils.setField(interceptor, "saTokenConfig", new SaTokenConfig().setTimeout(1234));
        assertEquals(1234, interceptor.resolveTokenExpireSeconds());
    }

    @SuppressWarnings("unchecked")
    @Test
    void onlySameInitiallyVerifiedRequestMayReuseAuthOnAsyncRedispatch() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        ValueOperations<String, String> values = mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "valid-token")).thenReturn(false);
        when(values.get(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L)).thenReturn("valid-token");
        AuthChainInterceptor interceptor = interceptor(redis);
        MockHttpServletRequest request = sseRequest("valid-token");
        MockHttpServletResponse response = new MockHttpServletResponse();

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(() -> StpUtil.getLoginIdByToken("valid-token")).thenReturn(42L);
            assertTrue(interceptor.preHandle(request, response, new Object()));
            request.setDispatcherType(DispatcherType.ASYNC);
            response.setContentType("text/event-stream");
            response.flushBuffer();
            assertTrue(interceptor.preHandle(request, response, new Object()));
            stp.verify(StpUtil::checkLogin);
        }
        verify(redis).expire(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L, 1234L, TimeUnit.SECONDS);
        assertEquals(200, response.getStatus());
    }

    @Test
    void unverifiedAsyncRequestFailsClosedWithoutWritingCommittedSseResponse() throws Exception {
        AuthChainInterceptor interceptor = interceptor(mock(StringRedisTemplate.class));
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/business/busi/prescription-task/1/events");
        request.setDispatcherType(DispatcherType.ASYNC);
        request.addHeader("X-Auth-Verified", "true");
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setContentType("text/event-stream");
        response.flushBuffer();

        assertFalse(interceptor.preHandle(request, response, new Object()));
        assertEquals(200, response.getStatus());
        assertEquals("", response.getContentAsString());
    }

    @Test
    void invalidInitialSseTokenFailsAsJsonBeforeStreamIsEstablished() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "invalid-token")).thenReturn(false);
        AuthChainInterceptor interceptor = interceptor(redis);
        MockHttpServletRequest request = sseRequest("invalid-token");
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setContentType("text/event-stream");

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(StpUtil::checkLogin).thenThrow(new IllegalStateException("expired"));
            assertFalse(interceptor.preHandle(request, response, new Object()));
        }
        assertEquals(401, response.getStatus());
        assertTrue(response.getContentType().startsWith("application/json"));
        assertTrue(response.getContentAsString().contains("401"));
    }

    private static MockHttpServletRequest sseRequest(String token) {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/business/busi/prescription-task/1/events");
        request.addHeader("Authorization", "Bearer " + token);
        return request;
    }

    private static AuthChainInterceptor interceptor(StringRedisTemplate redis) {
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        ReflectionTestUtils.setField(interceptor, "stringRedisTemplate", redis);
        ReflectionTestUtils.setField(interceptor, "objectMapper", new ObjectMapper());
        ReflectionTestUtils.setField(interceptor, "saTokenConfig", new SaTokenConfig().setTimeout(1234));
        return interceptor;
    }
}
