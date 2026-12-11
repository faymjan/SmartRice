package com.smartrice.gis.service.impl;

import cn.dev33.satoken.config.SaTokenConfig;
import cn.dev33.satoken.stp.StpUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.enums.UserStatusEnum;
import com.smartrice.gis.models.vo.AuthLoginVO;
import com.smartrice.gis.service.AuthService;
import com.smartrice.gis.service.SysUserService;
import com.smartrice.gis.utils.RsaUtils;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.concurrent.TimeUnit;

@Service
public class AuthServiceImpl implements AuthService {

    /**
     * 用户服务：用于按账号查询用户信息（读取 SYS_USER）
     */
    @Resource
    private SysUserService sysUserService;
    /**
     * Redis：用于 token 黑名单、userId->token 映射等
     */
    @Resource
    private StringRedisTemplate stringRedisTemplate;
    /**
     * Sa-Token 配置：主要用于获取 token-name、timeout（秒）
     */
    @Resource
    private SaTokenConfig saTokenConfig;

    /**
     * BCrypt 编码器：用于校验数据库中存储的密码哈希
     * 注意：数据库存储的是“加盐哈希后的结果”，不是前端 RSA 密文。
     */
    private final BCryptPasswordEncoder passwordEncoder = new BCryptPasswordEncoder();

    /**
     * RSA 私钥（PKCS#8，base64 或 PEM）
     * 建议通过环境变量注入，避免明文入库。
     */
    @Value("${security.rsa.private-key:}")
    private String rsaPrivateKey;

    @Override
    public AuthLoginVO loginByAccountPassword(String userAccount, String encryptedPassword) {
        // ===== 1) 基础入参校验 =====
        if (!StringUtils.hasText(userAccount) || !StringUtils.hasText(encryptedPassword)) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "invalid credentials");
        }

        // ===== 2) 查询用户（按账号）=====
        SysUser user = sysUserService.getOne(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUserAccount, userAccount.trim())
                .last("LIMIT 1"));
        if (user == null) {
            // 防账号枚举：统一返回“凭证错误”
            throw new BusinessException(HttpStatus.UNAUTHORIZED.getCode(), "invalid credentials");
        }

        // ===== 3) 状态校验（仅允许启用用户登录）=====
        UserStatusEnum statusEnum = UserStatusEnum.getUserStatusByValue(user.getStatus());
        if (statusEnum != UserStatusEnum.ENABLED) {
            throw new BusinessException(HttpStatus.FORBIDDEN.getCode(), "user disabled");
        }
        if (!StringUtils.hasText(user.getUserPassword())) {
            throw new BusinessException(HttpStatus.UNAUTHORIZED.getCode(), "invalid credentials");
        }

        // ===== 4) 密码校验 =====
        // 4.1 RSA 解密：前端传入 encryptedPassword（base64），后端用私钥解密得到明文
        String plainPassword = rsaDecrypt(encryptedPassword);
        // 4.2 BCrypt matches：用明文与数据库哈希进行比对
        if (!passwordEncoder.matches(plainPassword, user.getUserPassword())) {
            throw new BusinessException(HttpStatus.UNAUTHORIZED.getCode(), "invalid credentials");
        }

        // ===== 5) 单端会话策略 =====
        // 目标：同一账号只允许“最新 token”访问。
        // 做法：登录前先把旧 token 拉黑（可选但推荐），并清理 userId->token 映射。
        String userTokenKey = RedisKeys.USER_LOGIN_TOKEN_PREFIX + user.getId();
        String oldToken = stringRedisTemplate.opsForValue().get(userTokenKey);
        if (StringUtils.hasText(oldToken)) {
            // 断点建议：观察 oldToken 是否存在，以及 TTL 计算是否为 2592000（30天）或配置值
            long ttlSeconds = resolveBlacklistTtlSecondsForNonCurrentToken();
            if (ttlSeconds > 0) {
                stringRedisTemplate.opsForValue().set(
                        RedisKeys.JWT_EXPIRE_LIST_PREFIX + oldToken,
                        "replaced",
                        ttlSeconds,
                        TimeUnit.SECONDS
                );
            }
            stringRedisTemplate.delete(userTokenKey);
        }

        // ===== 6) Sa-Token 登录并返回 token =====
        StpUtil.login(user.getId());
        String tokenValue = StpUtil.getTokenValue();
        String tokenName = saTokenConfig.getTokenName();
        // 写入 userId -> token 映射（供 AuthChainInterceptor 做“最新 token 校验”）
        long ttlSeconds = resolveTokenTtlSeconds(tokenValue);
        if (ttlSeconds > 0) {
            stringRedisTemplate.opsForValue().set(userTokenKey, tokenValue, ttlSeconds, TimeUnit.SECONDS);
        }
        return new AuthLoginVO(tokenName, tokenValue, user.getId(), user.getUserRole());
    }

    @Override
    public void logout(String token) {
        // ===== 1) 拉黑 token（避免 logout 后 token 仍被使用）=====
        if (StringUtils.hasText(token)) {
            long ttlSeconds = resolveTokenTtlSeconds(token);
            if (ttlSeconds > 0) {
                String blacklistKey = RedisKeys.JWT_EXPIRE_LIST_PREFIX + token;
                stringRedisTemplate.opsForValue().set(blacklistKey, "logout", ttlSeconds, TimeUnit.SECONDS);
            }
            // ===== 2) 清理 userId->token 映射 =====
            // 仅当映射值 == 当前 token 时才删除（防止误删其它 token；虽然当前已是单端会话，这里仍保持谨慎）
            Object loginId = null;
            try {
                loginId = StpUtil.getLoginIdByToken(token);
            } catch (Exception ignore) {
                loginId = null;
            }
            Long userId = resolveUserId(loginId);
            if (userId != null) {
                String userTokenKey = RedisKeys.USER_LOGIN_TOKEN_PREFIX + userId;
                String mapped = stringRedisTemplate.opsForValue().get(userTokenKey);
                if (token.equals(mapped)) {
                    stringRedisTemplate.delete(userTokenKey);
                }
            }
        }

        // ===== 3) 退出 Sa-Token 会话 =====
        // 单端会话：直接 logout(userId) 可确保该账号会话彻底退出
        try {
            Object loginId = StringUtils.hasText(token) ? StpUtil.getLoginIdByToken(token) : null;
            Long userId = resolveUserId(loginId);
            if (userId != null) {
                StpUtil.logout(userId);
                return;
            }
        } catch (Exception ignore) {
            // ignore
        }
        StpUtil.logout();
    }

    private String rsaDecrypt(String encryptedPassword) {
        // 断点建议：如果这里抛错，说明没有正确配置 security.rsa.private-key
        if (!StringUtils.hasText(rsaPrivateKey)) {
            throw new BusinessException(HttpStatus.INTERNAL_SERVER_ERROR.getCode(), "RSA private key not configured");
        }
        return RsaUtils.decryptBase64WithPkcs8PrivateKey(encryptedPassword, rsaPrivateKey);
    }

    /**
     * 黑名单 TTL 必须跟随 Sa-Token timeout，避免真实状态不一致。
     * 优先取 token 剩余有效期；取不到时退化为 sa-token.timeout。
     */
    private long resolveTokenTtlSeconds(String token) {
        // 黑名单 TTL 必须跟随 Sa-Token timeout（避免“配置与真实状态不一致”）
        // 优先：如果 token 是“当前上下文 token”，则取剩余有效期（更精确）
        // 否则：回退到 sa-token.timeout（秒）
        String current = null;
        try {
            current = StpUtil.getTokenValue();
        } catch (Exception ignore) {
            current = null;
        }
        if (StringUtils.hasText(current) && current.equals(token)) {
            long remain = StpUtil.getTokenTimeout();
            if (remain > 0) return remain;
        }
        Long configured = saTokenConfig.getTimeout();
        if (configured != null && configured > 0) {
            return configured;
        }
        // timeout = -1（永久）不满足“TTL 跟随”要求，此处返回 0 表示不写入 Redis TTL
        return 0;
    }

    private long resolveBlacklistTtlSecondsForNonCurrentToken() {
        // 对“非当前上下文 token”（例如被新登录替换的旧 token），无法拿到剩余有效期
        // 因此直接使用 sa-token.timeout 作为黑名单 TTL（与你的要求一致）
        Long configured = saTokenConfig.getTimeout();
        if (configured != null && configured > 0) {
            return configured;
        }
        return 0;
    }

    private Long resolveUserId(Object loginId) {
        // loginId 可能是 Long/Integer/String，这里做安全解析
        if (loginId == null) return null;
        if (loginId instanceof Number n) return n.longValue();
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

