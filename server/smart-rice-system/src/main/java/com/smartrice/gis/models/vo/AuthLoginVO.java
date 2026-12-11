package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AuthLoginVO implements Serializable {
    /**
     * token 名称（header/cookie 名称）
     */
    private String tokenName;

    /**
     * token 值
     */
    private String tokenValue;

    /**
     * 用户ID
     */
    private Long userId;

    /**
     * 用户角色（ADMIN/COMMON）
     */
    private String role;
}

