package com.smartrice.gis.common.security;

import cn.dev33.satoken.config.SaTokenConfig;
import cn.dev33.satoken.stp.StpUtil;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.constants.RedisKeys;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.http.MediaType;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class SseAuthAsyncDispatchContractTest {

    @RestController
    static class Endpoint {
        final AtomicInteger creations = new AtomicInteger();
        SseEmitter emitter;

        @GetMapping(value = "/business/busi/prescription-task/1/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
        SseEmitter events() {
            creations.incrementAndGet();
            emitter = new SseEmitter();
            return emitter;
        }
    }

    @SuppressWarnings("unchecked")
    @Test
    void validInitialSseCompletesThroughAuthenticatedAsyncRedispatch() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        ValueOperations<String, String> values = mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "valid-token")).thenReturn(false);
        when(values.get(RedisKeys.USER_LOGIN_TOKEN_PREFIX + 42L)).thenReturn("valid-token");
        Endpoint endpoint = new Endpoint();
        MockMvc mvc = mvc(endpoint, redis);

        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(() -> StpUtil.getLoginIdByToken("valid-token")).thenReturn(42L);
            MvcResult initial = mvc.perform(get("/business/busi/prescription-task/1/events")
                            .header("Authorization", "Bearer valid-token"))
                    .andExpect(status().isOk()).andReturn();
            assertTrue(initial.getRequest().isAsyncStarted());
            assertEquals(1, endpoint.creations.get());
            endpoint.emitter.send(SseEmitter.event().name("succeeded").data("ok"));
            endpoint.emitter.complete();
            mvc.perform(asyncDispatch(initial))
                    .andExpect(status().isOk())
                    .andExpect(content().contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM));
            assertEquals(1, endpoint.creations.get());
            stp.verify(StpUtil::checkLogin);
        }
    }

    @Test
    void missingInitialTokenReturnsJson401WithoutCreatingAnEmitter() throws Exception {
        Endpoint endpoint = new Endpoint();
        mvc(endpoint, mock(StringRedisTemplate.class)).perform(
                        get("/business/busi/prescription-task/1/events"))
                .andExpect(status().isUnauthorized())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON));
        assertEquals(0, endpoint.creations.get());
    }

    @Test
    void invalidAndExpiredInitialTokensReturnJson401WithoutAnEmitter() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        Endpoint endpoint = new Endpoint();
        MockMvc mvc = mvc(endpoint, redis);
        try (MockedStatic<StpUtil> stp = mockStatic(StpUtil.class)) {
            stp.when(StpUtil::checkLogin).thenThrow(new IllegalStateException("invalid or expired"));
            for (String token : new String[] {"invalid-token", "expired-token"}) {
                mvc.perform(get("/business/busi/prescription-task/1/events")
                                .header("Authorization", "Bearer " + token))
                        .andExpect(status().isUnauthorized())
                        .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON));
            }
        }
        assertEquals(0, endpoint.creations.get());
    }

    @Test
    void logoutBlacklistedInitialTokenReturnsJson401WithoutAnEmitter() throws Exception {
        StringRedisTemplate redis = mock(StringRedisTemplate.class);
        when(redis.hasKey(RedisKeys.JWT_EXPIRE_LIST_PREFIX + "logout-token")).thenReturn(true);
        Endpoint endpoint = new Endpoint();
        mvc(endpoint, redis).perform(get("/business/busi/prescription-task/1/events")
                        .header("Authorization", "Bearer logout-token"))
                .andExpect(status().isUnauthorized())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON));
        assertEquals(0, endpoint.creations.get());
    }

    private static MockMvc mvc(Endpoint endpoint, StringRedisTemplate redis) {
        AuthChainInterceptor interceptor = new AuthChainInterceptor();
        ReflectionTestUtils.setField(interceptor, "stringRedisTemplate", redis);
        ReflectionTestUtils.setField(interceptor, "objectMapper", new ObjectMapper());
        ReflectionTestUtils.setField(interceptor, "saTokenConfig", new SaTokenConfig().setTimeout(1234));
        return MockMvcBuilders.standaloneSetup(endpoint).addInterceptors(interceptor).build();
    }
}
