package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.smartrice.gis.models.PgSnakeAuditEntity;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@EqualsAndHashCode(callSuper = true)
@TableName("sys_user")
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysUser extends PgSnakeAuditEntity implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    /**
     * 账号（必填）
     */
    @TableField("user_account")
    private String userAccount;

    /**
     * 密码（必填）
     */
    @TableField("user_password")
    private String userPassword;

    /**
     * 用户角色（必填）：ADMIN / COMMON
     */
    @TableField("user_role")
    private String userRole;

    @TableField("status")
    private String status;

    /**
     * 用户昵称
     */
    @TableField("user_name")
    private String userName;

    /**
     * 用户头像
     */
    @TableField("user_avatar")
    private String userAvatar;

    /**
     * 用户简介
     */
    @TableField("user_profile")
    private String userProfile;

    @TableField("name")
    private String name;

    @TableField("gender")
    private String gender;

    @TableField("birthday")
    private Date birthday;

    @TableField("email")
    private String email;

    @TableField("phone_number")
    private String phoneNumber;

    @TableField("address")
    private String address;
}
