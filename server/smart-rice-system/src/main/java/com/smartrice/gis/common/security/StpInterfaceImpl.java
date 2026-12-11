package com.smartrice.gis.common.security;

import cn.dev33.satoken.stp.StpInterface;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.enums.UserStatusEnum;
import com.smartrice.gis.service.SysUserService;
import jakarta.annotation.Resource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;

/**
 * Sa-Token 角色权限接口（当前版本仅基于 role 做鉴权）
 */
@Component
public class StpInterfaceImpl implements StpInterface {
    private static final String EMPTY_ROLE_MARKER = "_";

    @Resource
    private SysUserService sysUserService;
    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @Override
    public List<String> getPermissionList(Object loginId, String loginType) {
        // 当前项目仅基于 role 鉴权，权限点列表暂不启用
        return Collections.emptyList();
    }

    @Override
    public List<String> getRoleList(Object loginId, String loginType) {
        Long userId = resolveUserId(loginId);
        if (userId == null) {
            return Collections.emptyList();
        }
        String roleCacheKey = RedisKeys.USER_ROLE_CACHE_PREFIX + userId;

        // 1) 缓存优先
        String cachedRole = stringRedisTemplate.opsForValue().get(roleCacheKey);
        if (StringUtils.hasText(cachedRole)) {
            if (EMPTY_ROLE_MARKER.equals(cachedRole)) {
                return Collections.emptyList();
            }
            return Collections.singletonList(cachedRole);
        }

        // 2) 回源 DB
        SysUser user = sysUserService.getOne(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getId, userId)
                .last("LIMIT 1"));
        UserStatusEnum statusEnum = user == null ? null : UserStatusEnum.getUserStatusByValue(user.getStatus());
        if (user == null || statusEnum != UserStatusEnum.ENABLED || !StringUtils.hasText(user.getUserRole())) {
            stringRedisTemplate.opsForValue().set(
                    roleCacheKey,
                    EMPTY_ROLE_MARKER,
                    RedisKeys.USER_ROLE_EMPTY_CACHE_EXPIRE_SECONDS,
                    TimeUnit.SECONDS
            );
            return Collections.emptyList();
        }

        String role = user.getUserRole().trim();
        stringRedisTemplate.opsForValue().set(
                roleCacheKey,
                role,
                RedisKeys.USER_ROLE_CACHE_EXPIRE_SECONDS,
                TimeUnit.SECONDS
        );
        return Collections.singletonList(role);
    }

    private Long resolveUserId(Object loginId) {
        if (loginId == null) {
            return null;
        }
        if (loginId instanceof Number n) {
            return n.longValue();
        }
        if (loginId instanceof String s && StringUtils.hasText(s)) {
            try {
                return Long.parseLong(s.trim());
            } catch (NumberFormatException ignore) {
                return null;
            }
        }
        return null;
    }
}

