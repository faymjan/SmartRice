package com.smartrice.gis.models.vo;

import lombok.Data;

/**
 * 行政区划信息
 */
@Data
public class DistrictInfoVO {
    /**
     * 行政区划编码（国标码）
     */
    private String gb;

    /**
     * 父级行政区划编码
     */
    private String pgb;

    /**
     * 行政区划名称
     */
    private String name;

    /**
     * 边界轮廓数据（WKT格式）
     */
    private String boundary;

    /**
     * 中心点坐标
     */
    private Center center;

    /**
     * 行政级别
     */
    private Integer level;

    /**
     * 中心点坐标类
     */
    @Data
    public static class Center {
        /**
         * 经度
         */
        private Double lng;

        /**
         * 纬度
         */
        private Double lat;
    }

    /**
     * 子级区划列表
     */
    private DistrictInfoVO[] children;
}
