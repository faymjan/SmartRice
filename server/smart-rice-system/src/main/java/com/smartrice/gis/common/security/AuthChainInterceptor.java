package com.smartrice.gis.common.security;

import cn.dev33.satoken.config.SaTokenConfig;
import cn.dev33.satoken.stp.StpUtil;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.constants.RedisKeys;
import jakarta.annotation.Resource;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.extern.slf4j.Slf4j;
import org.slf4j.MDC;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.servlet.HandlerInterceptor;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

@Component
@Slf4j
public class AuthChainInterceptor implements HandlerInterceptor {
    private static final String VERIFIED_AUTH_ATTRIBUTE = AuthChainInterceptor.class.getName() + ".verifiedAuth";
    private static final Object VERIFIED_AUTH_MARKER = new Object();
    @Resource
    private StringRedisTemplate stringRedisTemplate;
    @Resource
    private ObjectMapper objectMapper;
    @Resource
    private SaTokenConfig saTokenConfig;

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) throws Exception {
        // Servlet async redispatch retains server-side request attributes. Only a
        // REQUEST that passed every check below can install this private marker.
        if (request.getDispatcherType() == DispatcherType.ASYNC
                && request.getAttribute(VERIFIED_AUTH_ATTRIBUTE) == VERIFIED_AUTH_MARKER) {
            return true;
        }
        String token = resolveToken(request);
        if (!StringUtils.hasText(token)) {
            logRejection(request, "AUTH_TOKEN_MISSING");
            writeAuthError(request, response, "未登录,请先登录");
            return false;
        }

        // 1. 黑名单校验
        String blacklistKey = RedisKeys.JWT_EXPIRE_LIST_PREFIX + token;
        Boolean exists = stringRedisTemplate.hasKey(blacklistKey);
        if (Boolean.TRUE.equals(exists)) {
            logRejection(request, "AUTH_TOKEN_BLACKLISTED");
            writeAuthError(request, response, "您的账号已经在其它设备登录,已被强制下线");
            return false;
        }

        // 2. Bind the already-sanitized header credential to Sa-Token's request
        // context. Controllers and annotation interceptors must observe the same
        // credential without accepting query-string tokens as a fallback.
        Object loginId;
        try {
            StpUtil.setTokenValueToStorage(token);
            StpUtil.checkLogin();
            loginId = StpUtil.getLoginIdByToken(token);
        } catch (Exception e) {
            logRejection(request, "AUTH_TOKEN_INVALID");
            writeAuthError(request, response, "登录凭证无效或已过期");
            return false;
        }
        if (loginId == null) {
            logRejection(request, "AUTH_LOGIN_ID_MISSING");
            writeAuthError(request, response, "登录凭证无效或已过期");
            return false;
        }

        // 3. 最新 token 映射校验（单端会话：仅允许最新 token 访问）
        String userTokenKey = RedisKeys.USER_LOGIN_TOKEN_PREFIX + loginId;
        String latestToken = stringRedisTemplate.opsForValue().get(userTokenKey);
        if (!token.equals(latestToken)) {
            logRejection(request, "AUTH_TOKEN_REPLACED");
            writeAuthError(request, response, "登录已失效，请重新登录");
            return false;
        }

        // 4. 续期 user-token 映射，保持与 token 生命周期一致（滑动续期）
        stringRedisTemplate.expire(userTokenKey, resolveTokenExpireSeconds(), TimeUnit.SECONDS);
        if (request.getDispatcherType() == DispatcherType.REQUEST) {
            request.setAttribute(VERIFIED_AUTH_ATTRIBUTE, VERIFIED_AUTH_MARKER);
        }
        return true;
    }

    long resolveTokenExpireSeconds() {
        Long configured = saTokenConfig.getTimeout();
        if (configured == null || configured <= 0) {
            throw new IllegalStateException("Sa-Token timeout must be a positive bounded duration");
        }
        return configured;
    }

    String resolveToken(HttpServletRequest request) {
        String auth = request.getHeader("Authorization");
        if (StringUtils.hasText(auth) && auth.startsWith("Bearer ")) {
            return auth.substring("Bearer ".length()).trim();
        }
        String satoken = request.getHeader("satoken");
        if (StringUtils.hasText(satoken)) {
            return satoken.trim();
        }
        return null;
    }

    private void writeAuthError(HttpServletRequest request, HttpServletResponse response, String msg) throws IOException {
        String contentType = response.getContentType();
        if (response.isCommitted() || (request.getDispatcherType() == DispatcherType.ASYNC
                && contentType != null && contentType.startsWith("text/event-stream"))) {
            // An established stream owns its response. Reject the dispatch,
            // without changing headers or writing a second body.
            return;
        }
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().write(objectMapper.writeValueAsString(Result.error(401, msg)));
    }

    private void logRejection(HttpServletRequest request, String errorClass) {
        log.warn("auth rejected requestId={} endpoint=AUTH_CHAIN method={} status=401 errorClass={}",
                MDC.get(RequestTraceFilter.REQUEST_ID_MDC_KEY), request.getMethod(), errorClass);
    }
}
