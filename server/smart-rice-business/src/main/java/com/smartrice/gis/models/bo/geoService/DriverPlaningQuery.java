package com.smartrice.gis.models.bo.geoService;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

/**
 * 驾车规划请求参数
 */
@Data
public class DriverPlaningQuery {
    //默认style
    public static final String DEFAULT_STYLE = "0";

    /**
     * 起点经纬度 (必填)
     * 格式示例: "116.35506,39.92277"
     * 范围: -180,-90,180,90
     */
    @NotNull(message = "起点坐标不能为空")
    private String orig;

    /**
     * 终点经纬度 (必填)
     * 格式示例: "116.39751,39.90854"
     * 范围: -180,-90,180,90
     */
    @NotNull(message = "终点坐标不能为空")
    private String dest;

    /**
     * 途径点经纬度字符串 (可选)
     * 格式示例: "116.35506,39.92277;116.35506,39.92277"
     * 两个坐标之间用分号隔开，坐标xy之间用逗号隔开
     */
    private String mid;

    /**
     * 路线类型 (默认0)
     * 可选值:
     * 0：最快路线（默认）
     * 1：最短路线
     * 2：避开高速
     * 3：步行
     */
    private String style = "0";
}
