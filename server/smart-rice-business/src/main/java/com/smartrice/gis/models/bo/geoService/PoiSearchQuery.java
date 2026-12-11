package com.smartrice.gis.models.bo.geoService;

import lombok.Builder;
import lombok.Data;

/**
 * 地名搜索
 * 检索参数:
 * 参数值	参数说明	参数类型	是否必备	备注（值域）
 * keyWord	搜索的关键字	String	必填	无
 * mapBound	查询的地图范围(“minx,miny,maxx,maxy”)	String	必填	-180,-90至180,90。
 * level	目前查询的级别	String	必填	1-18级
 * specify	指定行政区的国标码（行政区划编码表）严格按照行政区划编码表中的（名称，gb码）。如指定的行政区划编码是省以上级别则返回是统计数据（不包括直辖市）	String	可选	下载行政区划编码表。9位国标码，如：北京：156110000或北京。
 * queryType	搜索类型	String	必填	1:普通搜索（含地铁公交） 7：地名搜索
 * start	返回结果起始位（用于分页和缓存）默认0	String	必填	0-300，表示返回结果的起始位置。
 * count	返回的结果数量（用于分页和缓存）	String	必填	1-300，返回结果的条数。
 * dataTypes	数据分类（分类编码表）	String	可选	下载分类编码表，参数可以分类名称或分类编码。多个分类用","隔开(英文逗号)。
 * show	返回poi结果信息类别	String	可选	取值为1，则返回基本poi信息； 取值为2，则返回详细poi信息
 */
@Data
@Builder
public class PoiSearchQuery {
    /**
     * 搜索的关键字（必填）
     */
    private String keyWord;

    /**
     * 查询的地图范围（必填），格式："minx,miny,maxx,maxy"
     * 范围：-180,-90至180,90
     * 中国范围：73.0,3.5,135.5,53.5
     */
    @Builder.Default
    private String mapBound = "73.0,3.5,135.5,53.5";

    /**
     * 目前查询的级别（必填），1-18级
     */
    @Builder.Default
    private Integer level = 12;

    /**
     * 指定行政区的国标码（可选）
     * 9位国标码，如：北京：156110000或北京
     */
    private String specify;

    /**
     * 搜索类型（必填）
     * 1:普通搜索（含地铁公交） 7：地名搜索
     * 默认值：7（地名搜索）
     */
    @Builder.Default
    private Integer queryType = 7;

    /**
     * 返回结果起始位（必填），用于分页和缓存
     * 范围：0-300，默认值：0
     */
    @Builder.Default
    private Integer start = 0;

    /**
     * 返回的结果数量（必填），用于分页和缓存
     * 范围：1-300，默认值：300
     */
    @Builder.Default
    private Integer count = 300;

    /**
     * 数据分类（可选）
     * 多个分类用","隔开(英文逗号)
     */
    private String dataTypes;

    /**
     * 返回poi结果信息类别（可选）
     * 1：返回基本poi信息；2：返回详细poi信息
     * 默认值：1
     */
    @Builder.Default
    private Integer show = 1;
}
