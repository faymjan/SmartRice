package com.smartrice.gis.web.system;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.auth.ChangePasswordBO;
import com.smartrice.gis.models.bo.sysUser.SysUserBO;
import com.smartrice.gis.models.bo.sysUser.SysUserQuery;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.vo.SysUserVO;
import com.smartrice.gis.service.SysUserService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 用户管理接口
 */
@Validated
@RestController
@RequestMapping("/sys-user")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SysUserController {
    @Resource
    private SysUserService sysUserService;

    /**
     * 新增用户（ADMIN）。
     * 字段对齐：SYS_USER.user_account / user_password / user_role / status / user_name ...
     */
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SysUserBO bo) {
        sysUserService.createUser(bo);
        return Result.success();
    }

    /**
     * 删除用户（ADMIN）。
     *
     * @param id 用户主键 id
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        sysUserService.removeById(id);
        return Result.success();
    }

    /**
     * 更新用户信息（ADMIN）。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SysUserBO bo) {
        sysUserService.updateUser(bo);
        return Result.success();
    }

    /**
     * 按 id 获取用户详情。
     */
    @GetMapping("/{id}")
    public Result<SysUserVO> getById(@PathVariable Long id) {
        SysUser entity = sysUserService.getById(id);
        if (entity == null) {
            return Result.error(404, "user not found");
        }
        return Result.success(sysUserService.getVO(entity));
    }

    /**
     * 条件查询用户列表（不分页）。
     * 常用筛选字段：userAccount/userName/email/userRole/status。
     */
    @GetMapping("/list")
    public Result<List<SysUserVO>> listAll(SysUserQuery query) {
        return Result.success(sysUserService.listAllWithCondition(query));
    }

    /**
     * 条件分页查询用户列表。
     * 使用字段：`pageNum/pageSize`。
     */
    @GetMapping("/page")
    public PageResult<SysUserVO> page(SysUserQuery query) {
        return sysUserService.listByPage(query);
    }

    /**
     * 管理员修改指定用户的登录密码。
     * 入参：前端 RSA 加密的新密码与确认密码（或明文，兼容过渡期）。
     */
    @PostMapping("/{id}/change-password")
    public Result<Void> changePassword(@PathVariable("id") Long userId,
                                       @RequestBody @Validated ChangePasswordBO bo) {
        sysUserService.updatePassword(userId, bo.getEncryptedNewPassword(), bo.getEncryptedConfirmPassword());
        return Result.success();
    }
}
