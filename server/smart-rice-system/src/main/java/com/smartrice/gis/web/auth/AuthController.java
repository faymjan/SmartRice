package com.smartrice.gis.web.auth;

import cn.dev33.satoken.stp.StpUtil;
import com.smartrice.gis.common.ratelimit.LimitType;
import com.smartrice.gis.common.ratelimit.RateLimit;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.auth.AuthLoginBO;
import com.smartrice.gis.models.bo.auth.ChangePasswordBO;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.vo.AuthLoginVO;
import com.smartrice.gis.models.vo.AuthMeVO;
import com.smartrice.gis.service.AuthService;
import com.smartrice.gis.service.SysUserService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

/**
 * 认证接口（账号密码登录 + role 鉴权）
 */
@Validated
@RestController
@RequestMapping("/auth")
public class AuthController {

    @Resource
    private AuthService authService;
    @Resource
    private SysUserService sysUserService;

    /**
     * 账号密码登录（前端密码为 RSA 密文）
     */
    @PostMapping("/login")
    public Result<AuthLoginVO> login(@Validated @RequestBody AuthLoginBO bo) {
        return Result.success(authService.loginByAccountPassword(bo.getUserAccount(), bo.getEncryptedPassword()));
    }

    /**
     * 当前登录用户信息
     */
    @GetMapping("/me")
    public Result<AuthMeVO> me() {
        StpUtil.checkLogin();
        Long userId = StpUtil.getLoginIdAsLong();
        SysUser user = sysUserService.getById(userId);
        if (user == null) {
            return Result.error(404, "user not found");
        }
        AuthMeVO vo = new AuthMeVO(
                user.getId(),
                user.getUserAccount(),
                user.getUserRole(),
                user.getStatus(),
                user.getUserName(),
                user.getUserAvatar(),
                user.getUserProfile(),
                user.getCreateTime(),
                user.getUpdateTime()
        );
        return Result.success(vo);
    }

    /**
     * 退出登录（加入黑名单）
     */
    @PostMapping("/logout")
    public Result<Void> logout() {
        authService.logout(StpUtil.getTokenValue());
        return Result.success();
    }

    /**
     * 修改当前登录用户密码（前端 RSA 加密的新密码与确认密码）。
     */
    @PostMapping("/change-password")
    @RateLimit(time = 60, count = 10, type = LimitType.IP, message = "请求过于频繁，请稍后再试")
    public Result<Void> changePassword(@RequestBody @Validated ChangePasswordBO bo) {
        StpUtil.checkLogin();
        Long userId = StpUtil.getLoginIdAsLong();
        sysUserService.updatePassword(userId, bo.getEncryptedNewPassword(), bo.getEncryptedConfirmPassword());
        return Result.success("密码修改成功", null);
    }
}
