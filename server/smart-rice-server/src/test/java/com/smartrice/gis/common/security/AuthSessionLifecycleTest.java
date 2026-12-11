package com.smartrice.gis.common.security;

import cn.dev33.satoken.config.SaTokenConfig;
import cn.dev33.satoken.stp.StpUtil;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.service.impl.AuthServiceImpl;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AuthSessionLifecycleTest {

    @SuppressWarnings("unchecked")
    @Test
    void authenticatedRequestRenewsOnlyTheCurrentNamespacedMapping() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        ValueOperations<String, String> values = mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "token-current")).thenReturn(false);
        when(values.get(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L)).thenReturn("token-current");
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        ReflectionTestUtils.setField(interceptor, "stringRedisTemplate", redis);
        ReflectionTestUtils.setField(interceptor, "objectMapper", new ObjectMapper());
        ReflectionTestUtils.setField(interceptor, "saTokenConfig", new SaTokenConfig().setTimeout(1234));
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/auth/me");
        request.addHeader("Authorization", "Bearer token-current");

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(() -> StpUtil.getLoginIdByToken("token-current")).thenReturn(42L);
            assertTrue(interceptor.preHandle(request, new MockHttpServletResponse(), new Object()));
            stp.verify(() -> StpUtil.setTokenValueToStorage("token-current"));
            stp.verify(StpUtil::checkLogin);
        }

        verify(redis).expire(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L, 1234L, TimeUnit.SECONDS);
    }

    @SuppressWarnings("unchecked")
    @Test
    void logoutBlacklistsTokenForRemainingLifetimeAndDeletesOnlyMatchingMapping() {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        ValueOperations<String, String> values = mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        when(values.get(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L)).thenReturn("token-current");
        AuthServiceImpl service = new AuthServiceImpl();
        ReflectionTestUtils.setField(service, "stringRedisTemplate", redis);
        ReflectionTestUtils.setField(service, "saTokenConfig", new SaTokenConfig().setTimeout(1234));

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(StpUtil::getTokenValue).thenReturn("token-current");
            stp.when(StpUtil::getTokenTimeout).thenReturn(321L);
            stp.when(() -> StpUtil.getLoginIdByToken("token-current")).thenReturn(42L);
            service.logout("token-current");
            stp.verify(() -> StpUtil.logout(42L));
        }

        verify(values).set(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "token-current",
                "logout", 321L, TimeUnit.SECONDS);
        verify(redis).delete(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L);
    }

    @Test
    void inactiveOrExpiredTokenFailsClosedBeforeMappingRenewal() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "token-expired")).thenReturn(false);
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        ReflectionTestUtils.setField(interceptor, "stringRedisTemplate", redis);
        ReflectionTestUtils.setField(interceptor, "objectMapper", new ObjectMapper());
        ReflectionTestUtils.setField(interceptor, "saTokenConfig", new SaTokenConfig().setTimeout(1234));
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/auth/me");
        request.addHeader("Authorization", "Bearer token-expired");
        MockHttpServletResponse response = new MockHttpServletResponse();

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(StpUtil::checkLogin)
                    .thenThrow(new IllegalStateException("expired TEST_BEARER_TOKEN_7c22"));
            assertFalse(interceptor.preHandle(request, response, new Object()));
        }

        assertEquals(401, response.getStatus());
        assertFalse(response.getContentAsString().contains("TEST_BEARER_TOKEN_7c22"));
        verify(redis, never()).expire(anyString(), anyLong(), eq(TimeUnit.SECONDS));
    }
}
