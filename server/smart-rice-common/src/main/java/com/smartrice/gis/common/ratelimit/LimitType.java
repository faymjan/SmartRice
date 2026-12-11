package com.smartrice.gis.common.ratelimit;

/**
 * 限流维度类型
 */
public enum LimitType {
    /**
     * 按客户端 IP 限流（公共接口推荐）
     */
    IP,
    /**
     * 按接口方法维度限流
     */
    METHOD
}
