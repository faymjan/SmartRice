package com.smartrice.gis.config;

import cn.dev33.satoken.interceptor.SaInterceptor;
import com.smartrice.gis.common.security.AuthChainInterceptor;
import jakarta.annotation.Resource;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebAuthConfig implements WebMvcConfigurer {
    @Resource
    private AuthChainInterceptor authChainInterceptor;

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(authChainInterceptor)
                // 拦截所有业务接口，统一做登录态一致性校验
                .addPathPatterns("/**")
                // 公开鉴权入口：无需登录
                .excludePathPatterns(
                        "/auth/login",
                        "/health/live",
                        "/health/ready",
                        "/health/identity",
                        // 静态资源/错误页/常见文档资源：避免拦截导致页面加载异常
                        "/error",
                        "/assets/**",
                        "/static/**",
                        "/favicon.ico",
                        "/webjars/**",
                        "/swagger-ui/**",
                        "/v3/**"
                );

        // 启用 @SaCheckRole / @SaCheckPermission 等 Sa-Token 注解。
        // 登录态与单端 token 一致性仍由上面的 AuthChainInterceptor 先行校验，
        // 角色/权限由后端注解作为最终裁决。
        registry.addInterceptor(new SaInterceptor())
                .addPathPatterns("/**");
    }
}

