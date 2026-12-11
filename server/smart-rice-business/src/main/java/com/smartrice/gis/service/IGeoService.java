package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.geoService.DistrictQuery;
import com.smartrice.gis.models.bo.geoService.PoiSearchQuery;
import com.smartrice.gis.models.bo.geoService.WeatherQuery;
import com.smartrice.gis.models.vo.*;
import jakarta.validation.constraints.NotNull;

import java.util.Map;


/**
 * 地理服务
 */
public interface IGeoService {
    /**
     * poi检索
     *
     * @param poiSearchQuery 查询参数
     * @return 结果
     */
    PoiSearchResultVO doPoiSearchQuery(PoiSearchQuery poiSearchQuery);

    /**
     * 地理编码
     *
     * @param keyWord 关键词
     * @return 结果
     */
    GeocodingInfoVO doGeocoding(String keyWord);

    /**
     * 逆地理编码
     *
     * @param longitude 经度
     * @param latitude  纬度
     * @return 结果
     */
    ReverseGeocodingInfoVO doReverseGeocoding(Double longitude, Double latitude);

    /**
     * 驾车路线规划
     *
     * @param orig  起点
     * @param mid   途经点
     * @param dest  终点
     * @param style 路线类型: 0：最快路线（默认）; 1：最短路线；2：避开高速;3：步行
     * @return 结果
     */
    Map<String, Object> doDriverRoutePlaning(String orig, String mid, String dest, String style);

    /**
     * 行政区划
     *
     * @param districtQuery 查询参数
     * @return 结果
     */
    DistrictInfoVO doDistrictQuery(DistrictQuery districtQuery);

    /**
     * 查询城市天气信息
     * @param weatherQuery 查询参数
     * @return 结果
     */
    WeatherInfoVO doWeatherQuery( WeatherQuery weatherQuery);
}
