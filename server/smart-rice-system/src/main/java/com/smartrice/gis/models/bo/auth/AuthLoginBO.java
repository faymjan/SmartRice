package com.smartrice.gis.models.bo.auth;

import jakarta.validation.constraints.NotBlank;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AuthLoginBO implements Serializable {
    /**
     * 账号（用户名）
     */
    @NotBlank(message = "userAccount is required")
    private String userAccount;

    /**
     * 密码密文（前端 RSA 公钥加密后 base64 传输）
     */
    @NotBlank(message = "encryptedPassword is required")
    private String encryptedPassword;
}

