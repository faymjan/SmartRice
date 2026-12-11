package com.smartrice.gis.models.bo.monitor;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 内存信息
 */
@Data
public class MemEntity {
    /**
     * 内存总量（字节）
     */
    private Long total;

    /**
     * 已使用内存（字节）
     */
    private Long used;

    /**
     * 空闲内存（字节）
     */
    private Long free;

    /**
     * 内存使用率（百分比）
     */
    private BigDecimal usage;

    /**
     * 交换区总量（字节）
     */
    private Long swapTotal;

    /**
     * 交换区已使用（字节）
     */
    private Long swapUsed;

    /**
     * 交换区空闲（字节）
     */
    private Long swapFree;

    /**
     * 交换区使用率（百分比）
     */
    private BigDecimal swapUsage;

    /**
     * 页大小（字节）
     */
    private Long pageSize;

    /**
     * 物理内存总量（字节）
     */
    private Long physicalTotal;

    /**
     * 物理内存已使用（字节）
     */
    private Long physicalUsed;

    /**
     * 物理内存空闲（字节）
     */
    private Long physicalFree;

    /**
     * 物理内存使用率（百分比）
     */
    private BigDecimal physicalUsage;
}
