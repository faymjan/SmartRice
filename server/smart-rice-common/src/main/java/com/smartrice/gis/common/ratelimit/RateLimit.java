package com.smartrice.gis.common.ratelimit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * 接口限流注解（Redis + Lua + AOP）
 */
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface RateLimit {
    /**
     * 时间窗口（秒）
     */
    int time() default 60;

    /**
     * 时间窗口内允许访问次数
     */
    int count() default 30;

    /**
     * 限流维度：IP 或 METHOD
     */
    LimitType type() default LimitType.IP;

    /**
     * 自定义 key 片段，默认使用类名+方法名
     */
    String key() default "";

    /**
     * 触发限流时返回给客户端的提示语
     */
    String message() default "请求过于频繁，请稍后再试";
}
