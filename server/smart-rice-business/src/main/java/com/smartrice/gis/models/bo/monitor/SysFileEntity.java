package com.smartrice.gis.models.bo.monitor;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 系统文件信息
 */
@Data
public class SysFileEntity {
    /**
     * 盘符路径
     */
    private String dirName;

    /**
     * 文件系统类型
     */
    private String typeName;

    /**
     * 文件系统总大小（字节）
     */
    private Long total;

    /**
     * 文件系统已使用（字节）
     */
    private Long used;

    /**
     * 文件系统可用大小（字节）
     */
    private Long free;

    /**
     * 文件系统使用率（百分比）
     */
    private BigDecimal usage;

    /**
     * 磁盘读取次数
     */
    private Long diskReads;

    /**
     * 磁盘写入次数
     */
    private Long diskWrites;

    /**
     * 磁盘读取速度（字节/秒）
     */
    private Long readBytes;

    /**
     * 磁盘写入速度（字节/秒）
     */
    private Long writeBytes;

    /**
     * 磁盘队列长度
     */
    private Double queue;

    /**
     * 磁盘服务时间
     */
    private Double serviceTime;

    /**
     * 挂载点
     */
    private String mountPoint;

    /**
     * 选项
     */
    private String options;

    /**
     * 是否可用
     */
    private Boolean usable;
}
