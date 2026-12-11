package com.smartrice.gis.models.vo;

import lombok.Data;

/**
 * POI检索结果
 * 取值为1，则返回基本poi信息； 取值为2，则返回详细poi信息
 */
@Data
public class PoiSearchInfoVO {
    /**
     * 英文名称(show=2才返回,否则为null)
     */
    private String ename;

    /**
     * 英文地址(show=2才返回,否则为null)
     */
    private String eaddress;

    /**
     * 中文地址
     */
    private String address;

    /**
     * 省份编码(show=2才返回,否则为null)
     */
    private String provinceCode;

    /**
     * 区县名称(show=2才返回,否则为null)
     */
    private String county;

    /**
     * 类型名称(show=2才返回,否则为null)
     */
    private String typeName;

    /**
     * 数据来源
     */
    private String source;

    /**
     * 经纬度坐标，格式："经度,纬度"
     */
    private String lonlat;

    /**
     * 类型编码(show=2才返回,否则为null)
     */
    private String typeCode;

    /**
     * 区县编码(show=2才返回,否则为null)
     */
    private String countyCode;

    /**
     * 省份名称(show=2才返回,否则为null)
     */
    private String province;

    /**
     * 电话
     */
    private String phone;

    /**
     * POI类型
     */
    private String poiType;

    /**
     * 名称
     */
    private String name;

    /**
     * 热点ID
     */
    private String hotPointID;
}
