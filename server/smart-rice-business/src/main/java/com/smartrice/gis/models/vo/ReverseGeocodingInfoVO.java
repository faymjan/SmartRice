package com.smartrice.gis.models.vo;

import lombok.Data;

/**
 * 逆地理编码信息
 */
@Data
public class ReverseGeocodingInfoVO {
    /**
     * 格式化地址
     */
    private String formattedAddress;

    /**
     * 位置信息
     */
    private Location location;

    /**
     * 地址组件信息
     */
    private AddressComponent addressComponent;

    /**
     * 位置信息类
     */
    @Data
    public static class Location {
        /**
         * 经度
         */
        private Double lon;

        /**
         * 纬度
         */
        private Double lat;
    }

    /**
     * 地址组件类
     */
    @Data
    public static class AddressComponent {
        /**
         * 地址
         */
        private String address;

        /**
         * 城市
         */
        private String city;

        /**
         * 道路
         */
        private String road;

        /**
         * POI方位
         */
        private String poiPosition;

        /**
         * 地址方位
         */
        private String addressPosition;

        /**
         * 距离道路的距离（米）
         */
        private Integer roadDistance;

        /**
         * POI名称
         */
        private String poi;

        /**
         * 距离POI的距离（米）
         */
        private String poiDistance;

        /**
         * 距离地址的距离（米）
         */
        private Integer addressDistance;
    }
}
