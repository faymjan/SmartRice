package com.smartrice.gis.models.vo;

import lombok.Data;

import java.io.Serial;
import java.io.Serializable;

/**
 * 天气信息（精简版）
 * 仅保留前端展示所需字段：城市、天气现象、温度、体感、湿度、风、图标、更新时间等。
 */
@Data
public class WeatherInfoVO implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    /**
     * 城市名称（展示用）
     */
    private String cityName;

    /**
     * 天气现象（主类别），例如：Clouds、Rain
     */
    private String weatherMain;

    /**
     * 天气现象（描述），例如：阴，多云
     */
    private String weatherDescription;

    /**
     * 当前温度（摄氏度，取决于 units 配置）
     */
    private Double temperature;

    /**
     * 体感温度（摄氏度，取决于 units 配置）
     */
    private Double feelsLike;

    /**
     * 湿度（%）
     */
    private Integer humidity;

    /**
     * 风速（米/秒，取决于 OpenWeather 返回）
     */
    private Double windSpeed;

    /**
     * 风向角度（0-360）
     */
    private Integer windDeg;

    /**
     * 天气图标代码，例如：04d
     */
    private String icon;

    /**
     * 更新时间（Unix 时间戳，秒）
     */
    private Long updateTime;
}
