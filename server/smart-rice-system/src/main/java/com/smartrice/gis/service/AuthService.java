package com.smartrice.gis.service;

import com.smartrice.gis.models.vo.AuthLoginVO;

public interface AuthService {
    /**
     * 账号密码登录（前端密码为 RSA 加密密文）
     */
    AuthLoginVO loginByAccountPassword(String userAccount, String encryptedPassword);

    /**
     * 退出登录（加入黑名单）
     */
    void logout(String token);
}

