package com.smartrice.gis.common.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * 预签名 URL 返回对象
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PresignedUrlResult implements Serializable {
    private static final long serialVersionUID = 6239405888568383653L;

    /**
     * 对象键
     */
    private String key;

    /**
     * HTTP 方法（PUT/GET）
     */
    private String method;

    /**
     * 预签名 URL
     */
    private String url;

    /**
     * 过期秒数
     */
    private Long expireInSeconds;
}
