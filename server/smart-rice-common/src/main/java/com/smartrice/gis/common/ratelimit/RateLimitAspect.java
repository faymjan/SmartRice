package com.smartrice.gis.common.ratelimit;

import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.exception.RateLimitException;
import jakarta.servlet.http.HttpServletRequest;
import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.aspectj.lang.reflect.MethodSignature;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import java.lang.reflect.Method;
import java.util.Collections;
import java.util.Objects;

/**
 * 基于 Redis + Lua 的通用接口限流切面
 */
@Aspect
@Component
public class RateLimitAspect {
    private static final DefaultRedisScript<Long> RATE_LIMIT_SCRIPT = new DefaultRedisScript<>();

    static {
        RATE_LIMIT_SCRIPT.setLocation(new ClassPathResource("lua/rate_limit.lua"));
        RATE_LIMIT_SCRIPT.setResultType(Long.class);
    }

    private final StringRedisTemplate stringRedisTemplate;

    public RateLimitAspect(StringRedisTemplate stringRedisTemplate) {
        this.stringRedisTemplate = stringRedisTemplate;
    }

    @Around("@annotation(com.smartrice.gis.common.ratelimit.RateLimit)")
    public Object around(ProceedingJoinPoint joinPoint) throws Throwable {
        MethodSignature signature = (MethodSignature) joinPoint.getSignature();
        Method method = signature.getMethod();
        RateLimit rateLimit = method.getAnnotation(RateLimit.class);

        String key = buildLimitKey(rateLimit, method);
        Long pass = stringRedisTemplate.execute(
                RATE_LIMIT_SCRIPT,
                Collections.singletonList(key),
                String.valueOf(rateLimit.count()),
                String.valueOf(rateLimit.time())
        );
        if (pass == null || pass == 0L) {
            throw new RateLimitException(rateLimit.message());
        }
        return joinPoint.proceed();
    }

    private String buildLimitKey(RateLimit rateLimit, Method method) {
        String methodPart = StringUtils.hasText(rateLimit.key())
                ? rateLimit.key().trim()
                : method.getDeclaringClass().getSimpleName() + "#" + method.getName();
        if (rateLimit.type() == LimitType.METHOD) {
            return RedisKeys.API_RATE_LIMIT_PREFIX + "METHOD:" + methodPart;
        }
        String ip = resolveClientIp();
        return RedisKeys.API_RATE_LIMIT_PREFIX + "IP:" + methodPart + ":" + ip;
    }

    private String resolveClientIp() {
        ServletRequestAttributes attrs = (ServletRequestAttributes) RequestContextHolder.getRequestAttributes();
        if (attrs == null) {
            return "unknown";
        }
        HttpServletRequest request = attrs.getRequest();
        String xForwardedFor = request.getHeader("x-forwarded-for");
        if (StringUtils.hasText(xForwardedFor)) {
            return xForwardedFor.split(",")[0].trim();
        }
        String xRealIp = request.getHeader("x-real-ip");
        if (StringUtils.hasText(xRealIp)) {
            return xRealIp.trim();
        }
        return Objects.toString(request.getRemoteAddr(), "unknown");
    }
}
