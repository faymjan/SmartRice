package com.smartrice.gis.service.impl;

import cn.dev33.satoken.stp.StpUtil;
import cn.hutool.core.bean.BeanUtil;
import cn.dev33.satoken.config.SaTokenConfig;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SysUserMapper;
import com.smartrice.gis.models.bo.sysUser.SysUserBO;
import com.smartrice.gis.models.bo.sysUser.SysUserQuery;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.enums.UserStatusEnum;
import com.smartrice.gis.models.vo.SysUserVO;
import com.smartrice.gis.service.SysUserService;
import com.smartrice.gis.utils.RsaUtils;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Objects;

@Service
public class SysUserServiceImpl extends ServiceImpl<SysUserMapper, SysUser> implements SysUserService {
    @Resource
    private StringRedisTemplate stringRedisTemplate;
    @Resource
    private SaTokenConfig saTokenConfig;

    private final BCryptPasswordEncoder passwordEncoder = new BCryptPasswordEncoder();

    @Value("${security.rsa.private-key:}")
    private String rsaPrivateKey;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createUser(SysUserBO bo) {
        if (!checkUnique(bo, false)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "user account already exists");
        }
        validateUserStatusValue(bo.getStatus());
        SysUser entity = new SysUser();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        // 创建用户：密码必填。前端通常传 RSA 密文，后端解密后 BCrypt 加盐哈希入库（兼容过渡期明文）。
        entity.setUserPassword(normalizeAndEncodePasswordRequired(entity.getUserPassword()));
        if (!StringUtils.hasText(entity.getUserRole())) {
            entity.setUserRole(UserRoleConstants.COMMON);
        }
        if (entity.getStatus() == null) {
            entity.setStatus(String.valueOf(UserStatusEnum.ENABLED.getValue()));
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
        evictUserRoleCache(entity.getId());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateUser(SysUserBO bo) {
        if (!checkUnique(bo, true)) {
            throw new BusinessException(HttpStatus.CONFLICT.getCode(), "user account already exists");
        }
        validateUserStatusValue(bo.getStatus());
        SysUser existed = bo.getId() == null ? null : this.getById(bo.getId());
        if (existed == null) {
            throw new BusinessException(HttpStatus.NOT_FOUND.getCode(), "user not found");
        }
        SysUser entity = new SysUser();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        // 更新用户：密码改为“可选”字段。
        // - 如果请求带了 userPassword（非空），则视为要修改密码：做 RSA 解密 -> BCrypt
        // - 如果没带/为空：保持原密码不变（避免误覆盖为空）
        entity.setUserPassword(normalizeAndEncodePasswordOptional(entity.getUserPassword(), existed.getUserPassword()));
        entity.setUpdateTime(new Date());
        this.updateById(entity);
        evictUserRoleCache(entity.getId());
        handleStatusChangeAfterUpdate(existed, bo);
    }

    @Override
    public List<SysUserVO> listAllWithCondition(SysUserQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public PageResult<SysUserVO> listByPage(SysUserQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<SysUser> page = new Page<>(pageNum, pageSize);
        Page<SysUser> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    private LambdaQueryWrapper<SysUser> buildWrapper(SysUserQuery query) {
        LambdaQueryWrapper<SysUser> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.like(StringUtils.hasText(query.getUserAccount()), SysUser::getUserAccount, query.getUserAccount());
        wrapper.like(StringUtils.hasText(query.getUserName()), SysUser::getUserName, query.getUserName());
        wrapper.like(StringUtils.hasText(query.getEmail()), SysUser::getEmail, query.getEmail());
        wrapper.eq(StringUtils.hasText(query.getUserRole()), SysUser::getUserRole, query.getUserRole());
        wrapper.eq(StringUtils.hasText(query.getStatus()), SysUser::getStatus, query.getStatus());
        wrapper.orderByDesc(SysUser::getCreateTime);
        return wrapper;
    }

    private boolean checkUnique(SysUserBO bo, boolean isUpdate) {
        LambdaQueryWrapper<SysUser> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUser::getUserAccount, bo.getUserAccount());
        if (isUpdate && bo.getId() != null) {
            wrapper.ne(SysUser::getId, bo.getId());
        }
        return this.count(wrapper) == 0;
    }

    @Override
    public SysUserVO getVO(SysUser source) {
        if (source == null) {
            return null;
        }
        SysUserVO vo = new SysUserVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<SysUserVO> getVoList(List<SysUser> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }

    private void evictUserRoleCache(Long userId) {
        if (userId == null) {
            return;
        }
        stringRedisTemplate.delete(RedisKeys.USER_ROLE_CACHE_PREFIX + userId);
    }

    /**
     * 用户被禁用/冻结后，立即强制下线并清理会话映射，避免旧 token 继续访问。
     */
    private void handleStatusChangeAfterUpdate(SysUser existed, SysUserBO updateBO) {
        if (updateBO == null || updateBO.getId() == null || updateBO.getStatus() == null) {
            return;
        }
        String newStatus = updateBO.getStatus();
        String oldStatus = existed == null ? null : existed.getStatus();
        if (newStatus != null && newStatus.equals(oldStatus)) {
            return;
        }
        UserStatusEnum newStatusEnum = UserStatusEnum.getUserStatusByValue(newStatus);
        if (newStatusEnum == null) return;
        if (newStatusEnum != UserStatusEnum.DISABLED && newStatusEnum != UserStatusEnum.FROZEN) return;

        Long userId = updateBO.getId();
        String userTokenKey = RedisKeys.USER_LOGIN_TOKEN_PREFIX + userId;
        String token = stringRedisTemplate.opsForValue().get(userTokenKey);
        if (StringUtils.hasText(token)) {
            String blacklistKey = RedisKeys.JWT_EXPIRE_LIST_PREFIX + token;
            stringRedisTemplate.opsForValue().set(
                    blacklistKey,
                    RedisKeys.TOKEN_BLACKLIST_REASON_STATUS_CHANGED,
                    resolveBlacklistTtlSeconds(),
                    java.util.concurrent.TimeUnit.SECONDS
            );
        }
        stringRedisTemplate.delete(userTokenKey);
        StpUtil.logout(userId);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updatePassword(Long userId, String encryptedNewPassword, String encryptedConfirmPassword) {
        if (userId == null || userId <= 0) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "invalid user id");
        }
        if (!StringUtils.hasText(encryptedNewPassword) || !StringUtils.hasText(encryptedConfirmPassword)) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "password is required");
        }

        // 先解密后比对（若未配置私钥或解密失败则按明文比较，兼容过渡期）
        String newPlain = decryptMaybe(encryptedNewPassword);
        String confirmPlain = decryptMaybe(encryptedConfirmPassword);
        if (!Objects.equals(newPlain, confirmPlain)) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "two passwords are not equal");
        }
        // 与前端/BO 约束保持一致：至少 8 位（你们前端 Users/index.vue 也是 8 位）
        if (newPlain.length() < 8) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "password too short");
        }

        SysUser existed = this.getById(userId);
        if (existed == null) {
            throw new BusinessException(HttpStatus.NOT_FOUND.getCode(), "user not found");
        }

        SysUser entity = new SysUser();
        entity.setId(userId);
        // 这里使用“原输入”做归一化处理：支持 RSA 密文/明文/BCrypt hash（导入场景）
        entity.setUserPassword(normalizeAndEncodePasswordRequired(encryptedNewPassword));
        entity.setUpdateTime(new Date());
        this.updateById(entity);

        // 改密后强制下线 + 清理映射（单端会话）
        stringRedisTemplate.delete(RedisKeys.USER_LOGIN_TOKEN_PREFIX + userId);
        StpUtil.logout(userId);
    }

    private void validateUserStatusValue(String status) {
        if (status == null) return; // 未传：允许走 create 的默认逻辑 / update 的原值
        if (!StringUtils.hasText(status)) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "invalid user status");
        }
        if (UserStatusEnum.getUserStatusByValue(status.trim()) == null) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "invalid user status");
        }
    }

    /**
     * 密码处理（必填）：兼容 3 种输入
     * 1) 前端 RSA 密文：privateKey 存在则先解密再 BCrypt
     * 2) 前端明文（过渡期/调试）：解密失败则按明文 BCrypt
     * 3) 已是 BCrypt hash（$2a/$2b/$2y 开头）：直接落库，避免二次哈希
     */
    private String normalizeAndEncodePasswordRequired(String input) {
        if (!StringUtils.hasText(input)) {
            throw new BusinessException(HttpStatus.BAD_REQUEST.getCode(), "userPassword is required");
        }
        String trimmed = input.trim();
        if (isBcryptHash(trimmed)) {
            return trimmed;
        }
        String plain = decryptMaybe(trimmed);
        return passwordEncoder.encode(plain);
    }

    /**
     * 密码处理（可选）：updateUser 场景
     */
    private String normalizeAndEncodePasswordOptional(String input, String existedPassword) {
        if (!StringUtils.hasText(input)) {
            return existedPassword;
        }
        return normalizeAndEncodePasswordRequired(input);
    }

    private boolean isBcryptHash(String value) {
        if (!StringUtils.hasText(value)) return false;
        String v = value.trim();
        return v.startsWith("$2a$") || v.startsWith("$2b$") || v.startsWith("$2y$");
    }

    private String decryptMaybe(String input) {
        String s = input == null ? "" : input.trim();
        if (!StringUtils.hasText(s)) {
            return "";
        }
        // 若未配置私钥：直接按明文处理（避免本地调试/过渡期完全不可用）
        if (!StringUtils.hasText(rsaPrivateKey)) {
            return s;
        }
        try {
            return RsaUtils.decryptBase64WithPkcs8PrivateKey(s, rsaPrivateKey);
        } catch (Exception ignore) {
            // 解密失败：按明文处理（兼容过渡期）
            return s;
        }
    }

    /**
     * 黑名单 TTL 必须跟随 Sa-Token timeout（秒）
     */
    private long resolveBlacklistTtlSeconds() {
        // 与 application.yml 中 sa-token.timeout 对齐（单位：秒）
        // 这里不取“token剩余有效期”，因为禁用/冻结时可能没有当前请求 token 上下文
        Long timeout = saTokenConfig == null ? null : saTokenConfig.getTimeout();
        if (timeout != null && timeout > 0) {
            return timeout;
        }
        // timeout=-1（永久）会导致“黑名单 TTL 必须跟随 timeout”无法成立
        // 这里做保守退化：按 30 天写入，避免短 TTL 造成状态不一致
        return 2592000L;
    }
}
