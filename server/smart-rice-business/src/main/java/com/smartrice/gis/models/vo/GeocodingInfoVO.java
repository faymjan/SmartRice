package com.smartrice.gis.models.vo;

import lombok.Data;

/**
 * 地理编码信息VO
 */
@Data
public class GeocodingInfoVO {
    /**
     * 匹配得分
     */
    private Integer score;

    /**
     * 地址级别，如：门址、道路、POI等
     */
    private String level;

    /**
     * 经度
     */
    private String lon;

    /**
     * 纬度
     */
    private String lat;

    /**
     * 关键字（地址）
     */
    private String keyWord;
}
