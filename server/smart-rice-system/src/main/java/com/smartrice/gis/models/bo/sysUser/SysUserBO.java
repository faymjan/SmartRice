package com.smartrice.gis.models.bo.sysUser;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysUserBO implements Serializable {
    @NotNull(message = "user id is required", groups = UpdateGroup.class)
    private Long id;

    /**
     * 账号（SYS_USER.user_account）
     */
    @NotBlank(message = "userAccount is required", groups = {CreateGroup.class, UpdateGroup.class})
    private String userAccount;

    /**
     * 密码（SYS_USER.user_password）
     */
    @NotBlank(message = "userPassword is required", groups = {CreateGroup.class})
    private String userPassword;

    /**
     * 角色（SYS_USER.user_role）：ADMIN / COMMON
     */
    private String userRole;

    /**
     * 状态（SYS_USER.status）：1正常；0停用
     */
    private String status;

    /**
     * 昵称（SYS_USER.user_name）
     */
    private String userName;

    /**
     * 头像（SYS_USER.user_avatar）
     */
    private String userAvatar;

    /**
     * 简介（SYS_USER.user_profile）
     */
    private String userProfile;

    private String name;
    private String gender;
    private Date birthday;

//    @Email(message = "invalid email format", groups = {CreateGroup.class, UpdateGroup.class})
    private String email;

    private String phoneNumber;
    private String address;
    private String remark;
}
