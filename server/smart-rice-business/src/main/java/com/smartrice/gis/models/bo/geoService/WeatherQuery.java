package com.smartrice.gis.models.bo.geoService;

import jakarta.validation.constraints.NotEmpty;
import lombok.Data;

/**
 * # 查询接口: https://api.openweathermap.org/data/2.5/weather?q=%E5%B4%87%E6%98%8E%E5%8C%BA&appid=<OPENWEATHER_API_KEY>&units=metric&lang=zh_cn
 * 其中：
 * q: 城市名称
 * appid: 天地图API KEY
 * units:
 * lang: 中文
 */
@Data
public class WeatherQuery {
    //城市名称
    @NotEmpty(message = "城市名称不能为空")
    private String cityName;
}
