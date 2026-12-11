package com.smartrice.gis.service.impl;

import cn.hutool.json.JSONUtil;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.GeoServiceConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.geoService.DistrictQuery;
import com.smartrice.gis.models.bo.geoService.PoiSearchQuery;
import com.smartrice.gis.models.bo.geoService.WeatherQuery;
import com.smartrice.gis.models.vo.*;
import com.smartrice.gis.service.IGeoService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.ClientResponse;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.web.util.UriUtils;
import reactor.core.publisher.Mono;

/**
 * 地理服务默认实现
 * 当容器中没有其他 IGeoService 实现类时，自动加载此默认实现
 */
@Service("tdtGeoServiceImpl")
@Slf4j
public class GeoServiceImpl implements IGeoService {
    @Resource
    private GeoServiceConfig geoServiceConfig;
    @Resource(name = "geoServiceWebClient")
    private WebClient geoServiceWebClient;
    @Resource
    private ObjectMapper objectMapper;


    /**
     * 地理编码
     * 请求地址示例:
     * http://api.tianditu.gov.cn/geocoder?ds={"keyWord":"北京市海淀区莲花池西路28号"}&tk=您的密钥
     * 响应结果示例:
     * {
     *     "msg": "ok",
     *     "location": {
     *         "score": 100,
     *         "level": "门址",
     *         "lon": "116.290158",
     *         "lat": "39.894696",
     *         "keyWord": "北京市海淀区莲花池西路28号"
     *     },
     *     "searchVersion": "7.5.0V",
     *     "status": "0"
     * }
     *
     * 响应接口
     * 参数值	参数说明	参数类型	备注（值域）
     * status	返回状态	string	0：正常返回，101：结果为空，404：出错。
     * msg	返回信息	string	OK：正常，其他异常。
     * location	地址信息	json	地址信息
     *
     * @param keyWord 关键词
     * @return
     */
    @Override
    public GeocodingInfoVO doGeocoding(String keyWord) {
        if (keyWord == null || keyWord.trim().isEmpty()) {
            throw new BusinessException("keyWord 不能为空");
        }

        String geocodingUrl = geoServiceConfig.getTdt().getGeocoding().getUrl();
        if (geocodingUrl == null || geocodingUrl.trim().isEmpty()) {
            throw new BusinessException("未配置天地图地理编码服务地址");
        }

        String keywordTrimmed = keyWord.trim();
        String dsJson;
        try {
            dsJson = objectMapper.writeValueAsString(Map.of("keyWord", keywordTrimmed));
        } catch (JsonProcessingException e) {
            throw new BusinessException("构建地理编码参数失败", e);
        }

        String dsEncoded = UriUtils.encodeQueryParam(dsJson, StandardCharsets.UTF_8);
        String url = geocodingUrl + "?ds=" + dsEncoded + "&tk=" + geoServiceConfig.getTdt().getKey();
        log.info("Calling TianDiTu geocoding service");

        Map<String, Object> resp = getTdtMap(url);

        if (resp == null || resp.isEmpty()) {
            throw new BusinessException("天地图地理编码服务返回为空");
        }

        String status = resp.get("status") != null ? String.valueOf(resp.get("status")) : null;
        String msg = resp.get("msg") != null ? String.valueOf(resp.get("msg")) : "";
        if (!"0".equals(status)) {
            if ("101".equals(status)) {
                GeocodingInfoVO empty = new GeocodingInfoVO();
                empty.setKeyWord(keywordTrimmed);
                return empty;
            }
            throw new BusinessException("天地图地理编码失败(" + status + ")" + (msg.isBlank() ? "" : (" - " + msg)));
        }

        Object locationObj = resp.get("location");
        if (!(locationObj instanceof Map<?, ?> locationMap)) {
            throw new BusinessException("天地图地理编码返回缺少 location 字段");
        }

        GeocodingInfoVO result = objectMapper.convertValue(locationMap, GeocodingInfoVO.class);
        if (result.getKeyWord() == null || result.getKeyWord().trim().isEmpty()) {
            result.setKeyWord(keywordTrimmed);
        }
        return result;
    }

    /**
     * 逆地理编码
     * 请求地址示例:
     * http://api.tianditu.gov.cn/geocoder?postStr={%27lon%27:116.37304,%27lat%27:39.92594,%27ver%27:1}&type=geocode&tk=<TDT_CLIENT_KEY>
     * 响应结果示例:
     * {
     *     "result": {
     *         "formatted_address": "北京市西城区什刹海街道西什库大街19号院",
     *         "location": {
     *             "lon": 116.37304,
     *             "lat": 39.92594
     *         },
     *         "addressComponent": {
     *             "address": "西什库大街19号院",
     *             "town": "什刹海街道",
     *             "nation": "中国",
     *             "city": "",
     *             "county_code": "156110102",
     *             "poi_position": "西南",
     *             "county": "西城区",
     *             "city_code": "",
     *             "address_position": "西南",
     *             "poi": "西什库大街19号院",
     *             "province_code": "156110000",
     *             "town_code": "156110102012",
     *             "province": "北京市",
     *             "road": "大红罗厂街",
     *             "road_distance": 49,
     *             "address_distance": 21,
     *             "poi_distance": 21
     *         }
     *     },
     *     "msg": "ok",
     *     "status": "0"
     * }
     *
     * 参数值	参数说明	参数类型	返回条件	备注（值域）
     * result	响应的具体信息	Json	有结果时返回
     * status	状态	String（0：正确，1：错误，404：出错。）	必返回
     * msg	响应信息是否有	String（OK：有信息）	必返回	Status=404时返回错误信息。
     * result:
     * 参数值	参数说明	参数类型	返回条件	备注（值域）
     * addressComponent	此点的具体信息（分类）	Json	必返回
     * formatted_address	详细地址	String	必返回
     * location	此点坐标	Json	必返回	-180。
     * addressComponent
     * 参数值	参数说明	参数类型	返回条件	备注（值域）
     * address	此点最近地点信息	string	必返回
     * address_distince	此点距离最近地点信息距离	int	必返回
     * address_position	此点在最近地点信息方向	string	必返回
     * city	此点所在国家或城市或区县	string	必返回
     * poi	距离此点最近poi点	string	必返回
     * poi_distince	距离此点最近poi点的距离	int	必返回
     * poi_position	此点在最近poi点的方向	string	必返回
     * road	距离此点最近的路	string	必返回
     * road_distince	此点距离此路的距离	int	必返回
     * location：
     * 参数值	参数说明	参数类型	返回条件	备注（值域）
     * lon	此点坐标x值	string	必返回	
     * lat	此点坐标y值	string	必返回
     *
     * @param longitude 经度
     * @param latitude 纬度
     * @return 逆地理编码结果
     */
    @Override
    public ReverseGeocodingInfoVO doReverseGeocoding(Double longitude, Double latitude) {
        if (longitude == null || latitude == null) {
            throw new BusinessException("经纬度不能为空");
        }
        if (longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) {
            throw new BusinessException("经纬度超出有效范围");
        }

        String geocodingUrl = geoServiceConfig.getTdt().getGeocoding().getUrl();
        if (geocodingUrl == null || geocodingUrl.trim().isEmpty()) {
            throw new BusinessException("未配置天地图逆地理编码服务地址");
        }

        String postStrJson;
        try {
            postStrJson = objectMapper.writeValueAsString(Map.of(
                    "lon", longitude,
                    "lat", latitude,
                    "ver", 1
            ));
        } catch (JsonProcessingException e) {
            throw new BusinessException("构建逆地理编码参数失败", e);
        }

        String postStrEncoded = UriUtils.encodeQueryParam(postStrJson, StandardCharsets.UTF_8);
        String url = geocodingUrl
                + "?postStr=" + postStrEncoded
                + "&type=geocode"
                + "&tk=" + geoServiceConfig.getTdt().getKey();
        log.info("Calling TianDiTu reverse-geocoding service");

        Map<String, Object> resp = getTdtMap(url);

        if (resp == null || resp.isEmpty()) {
            throw new BusinessException("天地图逆地理编码服务返回为空");
        }

        String status = resp.get("status") != null ? String.valueOf(resp.get("status")) : null;
        String msg = resp.get("msg") != null ? String.valueOf(resp.get("msg")) : "";
        if (!"0".equals(status)) {
            throw new BusinessException("天地图逆地理编码失败(" + status + ")" + (msg.isBlank() ? "" : (" - " + msg)));
        }

        Object resultObj = resp.get("result");
        if (!(resultObj instanceof Map<?, ?> resultMap)) {
            throw new BusinessException("天地图逆地理编码返回缺少 result 字段");
        }

        Map<String, Object> normalizedResult = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : resultMap.entrySet()) {
            if (entry.getKey() == null) continue;
            String key = String.valueOf(entry.getKey());
            Object value = entry.getValue();
            if ("formatted_address".equals(key)) {
                normalizedResult.put("formattedAddress", value);
            } else if ("addressComponent".equals(key) && value instanceof Map<?, ?> acMap) {
                Map<String, Object> normalizedAc = new LinkedHashMap<>();
                for (Map.Entry<?, ?> acEntry : acMap.entrySet()) {
                    if (acEntry.getKey() == null) continue;
                    String acKey = String.valueOf(acEntry.getKey());
                    Object acValue = acEntry.getValue();
                    switch (acKey) {
                        case "poi_position" -> normalizedAc.put("poiPosition", acValue);
                        case "address_position" -> normalizedAc.put("addressPosition", acValue);
                        case "road_distance" -> normalizedAc.put("roadDistance", acValue);
                        case "poi_distance" -> normalizedAc.put("poiDistance", acValue);
                        case "address_distance" -> normalizedAc.put("addressDistance", acValue);
                        default -> normalizedAc.put(acKey, acValue);
                    }
                }
                normalizedResult.put("addressComponent", normalizedAc);
            } else {
                normalizedResult.put(key, value);
            }
        }

        return objectMapper.convertValue(normalizedResult, ReverseGeocodingInfoVO.class);
    }


    @Override
    public Map<String, Object> doDriverRoutePlaning(String orig, String mid, String dest, String style) {
        if (orig == null || orig.trim().isEmpty()) {
            throw new BusinessException("orig 不能为空");
        }
        if (dest == null || dest.trim().isEmpty()) {
            throw new BusinessException("dest 不能为空");
        }

        String styleValue = (style == null || style.trim().isEmpty()) ? "0" : style.trim();
        String tdtKey = geoServiceConfig.getTdt().getKey();
        if (tdtKey == null || tdtKey.trim().isEmpty()) {
            throw new BusinessException("未配置天地图服务 key");
        }
        String drivingRouteUrl = geoServiceConfig.getTdt().getDrivingRoute().getUrl();
        if (drivingRouteUrl == null || drivingRouteUrl.trim().isEmpty()) {
            throw new BusinessException("未配置天地图驾车规划服务地址");
        }

        try {
            Map<String, Object> post = new LinkedHashMap<>();
            post.put("orig", orig.trim());
            post.put("dest", dest.trim());
            post.put("style", styleValue);
            if (mid != null && !mid.trim().isEmpty()) {
                post.put("mid", mid.trim());
            }

            String postStrJson = objectMapper.writeValueAsString(post);
            String postStrEncoded = UriUtils.encodeQueryParam(postStrJson, StandardCharsets.UTF_8);
            String url = drivingRouteUrl.trim()
                    + "?postStr=" + postStrEncoded
                    + "&type=search"
                    + "&tk=" + tdtKey;
            log.info("Calling TianDiTu driving-route service");

            String xmlResponse = geoServiceWebClient.get()
                    .uri(URI.create(url))
                    .exchangeToMono(response -> {
                        if (response.statusCode().is2xxSuccessful()) {
                            return response.bodyToMono(String.class);
                        }
                        return response.bodyToMono(String.class)
                                .defaultIfEmpty("")
                                .flatMap(body -> Mono.error(new BusinessException(
                                        response.statusCode().value(),
                                        "天地图驾车规划请求失败: HTTP " + response.statusCode().value()
                                                + (body.isBlank() ? "" : (", body=" + body))
                                )));
                    })
                    .block();

            if (xmlResponse == null || xmlResponse.trim().isEmpty()) {
                throw new BusinessException("驾车规划路线请求失败");
            }

            return JSONUtil.xmlToJson(xmlResponse);
        } catch (Exception e) {
            log.error("调用天地图-驾车规划路线api失败, failureType={}", e.getClass().getSimpleName());
            if (e instanceof BusinessException be) {
                throw be;
            }
            throw new BusinessException("调用天地图-驾车规划路线api失败");
        }
    }


    /**
     * 行政区划查询
     * 请求地址示例: http://api.tianditu.gov.cn/v2/administrative?
     *  keyword=156110000&
     *  childLevel=0&
     *  extensions=true&
     *  tk=您的密钥
     * 返回：
     * {
     *     "status": 200,
     *     "message": "成功",
     *     "data": {
     *         "suggestion": [],
     *         "district": [{
     *             "gb": "156110000",
     *             "name": "北京市",
     *             "boundary": "MULTIPOLYGON(((116.666886 40.976711,116.681259 40.944229,116.710823 40.93206,116.711319 40.909203,116.715507 40.900963,......)))",
     *             "center": {
     *                 "lng": 116.718412,
     *                 "lat": 39.903857
     *             },
     *             "level": 4
     *         }]
     *     }
     * }
     * 请求参数说明:
     * 参数名	必选	类型	说明	默认值
     * keyword	是	string	规则：只支持单个关键词语搜索
     * 关键词支持：行政区划名称、行政区划编码
     * 例如，keyword='北京' 或 keyword='156110000'
     * 说明：仅行政区划名称支持模糊查询
     * 注：keyword只有一个字符时，将只返回suggestion字段值，不返回district字段值	无默认值
     * childLevel	否	string	规则：设置显示下级行政区级数（行政区级别包括：国家、省/直辖市、市、区/县多级数据
     * 可选值：0、1、2、3
     * 0：不返回下级行政区
     * 1：返回下一级行政区
     * 2：返回下两级行政区
     * 3：返回下三级行政区
     * 需要在此特殊说明，目前部分城市和省直辖县因为没有区县的概念，故在省级下方直接显示区县。
     * 例如：河南-济源	0
     * extensions	否	boolean	是否需要轮廓数据
     * 可选值：true、false
     * true：返回轮廓数据
     * false：不返回轮廓数据	false
     * 返回参数说明:
     * 参数名	类型	说明
     * message	string	返回描述
     * status	number	200 正常，其他异常请看描述
     * data	json	行政区划信息
     * data中参数信息:
     * 参数名	类型	说明
     * suggestion	array	建议搜索词
     * 说明：模糊匹配结果列表，如果只匹配到一条，该字段值为空
     * district	array	行政区划信息
     * district中参数信息:
     * 参数名	类型	说明
     * name	string	行政区划名称
     * gb	string	行政区划编码
     * boundary	string	轮廓数据
     * center	json	中心点坐标
     * level	number	行政区划级别：
     * 国家级：5
     * 省级：4
     * 市级：3
     * 区县级：2
     * children	array	下级行政区划信息
     * children中参数信息:
     * 参数名	类型	说明
     * name	string	行政区划名称
     * gb	string	行政区划编码
     * center	json	中心点坐标
     * level	number	行政区划级别：
     * 国家级：5
     * 省级：4
     * 市级：3
     * 区县级：2
     * children	array	下级行政区划信息
     * center中参数信息:
     * 参数名	类型	说明
     * lng	double	经度
     * lat	double	纬度
     *
     * @param districtQuery 查询参数
     * @return 查询结果结果
     */
    @Override
    public DistrictInfoVO doDistrictQuery(DistrictQuery districtQuery) {
        if (districtQuery == null) {
            throw new BusinessException("请求参数不能为空");
        }
        if (districtQuery.getKeyword() == null || districtQuery.getKeyword().trim().isEmpty()) {
            throw new BusinessException("keyword 不能为空");
        }

        String districtUrl = geoServiceConfig.getTdt().getDistrict().getUrl();
        if (districtUrl == null || districtUrl.trim().isEmpty()) {
            throw new BusinessException("未配置天地图行政区划服务地址");
        }
        String tdtKey = geoServiceConfig.getTdt().getKey();
        if (tdtKey == null || tdtKey.trim().isEmpty()) {
            throw new BusinessException("未配置天地图服务 key");
        }

        String keyword = districtQuery.getKeyword().trim();
        int childLevel = districtQuery.getChildLevel() == null ? 0 : districtQuery.getChildLevel();
        if (childLevel < 0 || childLevel > 3) {
            throw new BusinessException("childLevel 取值范围应为 0-3");
        }
        boolean extensions = districtQuery.getExtensions() != null && districtQuery.getExtensions();

        String keywordEncoded = UriUtils.encodeQueryParam(keyword, StandardCharsets.UTF_8);
        String url = districtUrl.trim()
                + "?keyword=" + keywordEncoded
                + "&childLevel=" + childLevel
                + "&extensions=" + extensions
                + "&tk=" + tdtKey;
        log.info("Calling TianDiTu administrative-division service: keyword={}, childLevel={}, extensions={}",
                keyword, childLevel, extensions);

        Map<String, Object> resp = getTdtMap(url);

        if (resp == null || resp.isEmpty()) {
            throw new BusinessException("天地图行政区划服务返回为空");
        }

        Integer status = asInteger(resp.get("status"));
        String message = resp.get("message") != null ? String.valueOf(resp.get("message")) : "";
        if (status == null) {
            throw new BusinessException("天地图行政区划服务返回缺少 status 字段");
        }
        if (status != 200) {
            throw new BusinessException("天地图行政区划查询失败(" + status + ")" + (message.isBlank() ? "" : (" - " + message)));
        }

        Object dataObj = resp.get("data");
        if (!(dataObj instanceof Map<?, ?> dataMap)) {
            throw new BusinessException("天地图行政区划服务返回缺少 data 字段");
        }

        Object districtObj = dataMap.get("district");
        if (districtObj instanceof List<?> districtList && !districtList.isEmpty()) {
            Object first = districtList.get(0);
            if (first instanceof Map<?, ?> firstMap) {
                return objectMapper.convertValue(firstMap, DistrictInfoVO.class);
            }
        }
        if (districtObj instanceof Map<?, ?> districtMap) {
            return objectMapper.convertValue(districtMap, DistrictInfoVO.class);
        }
        throw new BusinessException("未查询到匹配的行政区划数据");
    }

    /**
     * 请求地址示例:https://api.openweathermap.org/data/2.5/weather?q=崇明区&appid=<OPENWEATHER_API_KEY>&units=metric&lang=zh_cn
     *
     * 检索结果示例:
     * {
     *     "coord": {
     *         "lon": 121.3927,
     *         "lat": 31.6255
     *     },
     *     "weather": [
     *         {
     *             "id": 804,
     *             "main": "Clouds",
     *             "description": "阴，多云",
     *             "icon": "04d"
     *         }
     *     ],
     *     "base": "stations",
     *     "main": {
     *         "temp": 16.97,
     *         "feels_like": 16.99,
     *         "temp_min": 16.97,
     *         "temp_max": 16.97,
     *         "pressure": 1014,
     *         "humidity": 87,
     *         "sea_level": 1014,
     *         "grnd_level": 1014
     *     },
     *     "visibility": 10000,
     *     "wind": {
     *         "speed": 3.17,
     *         "deg": 322,
     *         "gust": 4
     *     },
     *     "clouds": {
     *         "all": 100
     *     },
     *     "dt": 1776397221,
     *     "sys": {
     *         "country": "CN",
     *         "sunrise": 1776374647,
     *         "sunset": 1776421420
     *     },
     *     "timezone": 28800,
     *     "id": 1806840,
     *     "name": "Chongming",
     *     "cod": 200
     * }
     *
     * 状态码: 200正常,其它失败
     *
     * @param weatherQuery 查询参数
     * @return 天气信息
     */
    @Override
    @Cacheable(
            cacheNames = "geo:weather",
            key = "#weatherQuery.cityName == null || #weatherQuery.cityName.trim().isEmpty() ? 'default' : #weatherQuery.cityName.trim()",
            condition = "#weatherQuery != null",
            unless = "#result == null"
    )
    public WeatherInfoVO doWeatherQuery(WeatherQuery weatherQuery) {
        if (weatherQuery == null) {
            throw new BusinessException("请求参数不能为空");
        }

        String cityName = weatherQuery.getCityName() != null ? weatherQuery.getCityName().trim() : "";
        if (cityName.isEmpty()) {
            cityName = Optional.ofNullable(geoServiceConfig.getOpenweather().getWeather().getQ()).orElse("").trim();
        }
        if (cityName.isEmpty()) {
            throw new BusinessException("cityName 不能为空");
        }

        String weatherUrl = geoServiceConfig.getOpenweather().getWeather().getUrl();
        if (weatherUrl == null || weatherUrl.trim().isEmpty()) {
            throw new BusinessException("未配置 OpenWeather 天气服务地址");
        }
        String openWeatherKey = geoServiceConfig.getOpenweather().getKey();
        if (openWeatherKey == null || openWeatherKey.trim().isEmpty()) {
            throw new BusinessException("未配置 OpenWeather key");
        }

        String units = Optional.ofNullable(geoServiceConfig.getOpenweather().getWeather().getUnits()).orElse("metric");
        String lang = Optional.ofNullable(geoServiceConfig.getOpenweather().getWeather().getLang()).orElse("zh_cn");

        String cityEncoded = UriUtils.encodeQueryParam(cityName, StandardCharsets.UTF_8);
        String unitsEncoded = UriUtils.encodeQueryParam(units, StandardCharsets.UTF_8);
        String langEncoded = UriUtils.encodeQueryParam(lang, StandardCharsets.UTF_8);

        String url = weatherUrl.trim()
                + "?q=" + cityEncoded
                + "&appid=" + openWeatherKey.trim()
                + "&units=" + unitsEncoded
                + "&lang=" + langEncoded;
        log.info("OpenWeather query requested for city: {}", cityName);

        Map<String, Object> resp = geoServiceWebClient.get()
                .uri(URI.create(url))
                .exchangeToMono(response -> {
                    if (response.statusCode().is2xxSuccessful()) {
                        return response.bodyToMono(new org.springframework.core.ParameterizedTypeReference<Map<String, Object>>() {});
                    }
                    return response.bodyToMono(String.class)
                            .defaultIfEmpty("")
                            .flatMap(body -> Mono.error(new BusinessException(
                                    response.statusCode().value(),
                                    "OpenWeather 请求失败: HTTP " + response.statusCode().value()
                                            + (body.isBlank() ? "" : (", body=" + body))
                            )));
                })
                .block();

        if (resp == null || resp.isEmpty()) {
            throw new BusinessException("OpenWeather 服务返回为空");
        }

        Integer cod = asInteger(resp.get("cod"));
        if (cod == null) {
            throw new BusinessException("OpenWeather 返回缺少 cod 字段");
        }
        if (cod != 200) {
            String msg = resp.get("message") != null ? String.valueOf(resp.get("message")) : "";
            throw new BusinessException("OpenWeather 查询失败(" + cod + ")" + (msg.isBlank() ? "" : (" - " + msg)));
        }

        WeatherInfoVO vo = new WeatherInfoVO();

        // 城市：优先使用 OpenWeather 返回的 name；若为空则回退到请求 cityName（含默认配置）
        String respName = resp.get("name") != null ? String.valueOf(resp.get("name")).trim() : "";
        vo.setCityName(!respName.isEmpty() ? respName : cityName);

        // 更新时间：OpenWeather 的 dt 为 Unix 秒级时间戳
        vo.setUpdateTime(asLong(resp.get("dt")));

        // weather[0]：用于前端主展示
        if (resp.get("weather") instanceof List<?> weathers && !weathers.isEmpty() && weathers.get(0) instanceof Map<?, ?> w0) {
            Object main = w0.get("main");
            Object desc = w0.get("description");
            Object icon = w0.get("icon");
            vo.setWeatherMain(main != null ? String.valueOf(main) : null);
            vo.setWeatherDescription(desc != null ? String.valueOf(desc) : null);
            vo.setIcon(icon != null ? String.valueOf(icon) : null);
        }

        // main
        if (resp.get("main") instanceof Map<?, ?> mainMap) {
            vo.setTemperature(asDouble(mainMap.get("temp")));
            vo.setFeelsLike(asDouble(mainMap.get("feels_like")));
            vo.setHumidity(asInteger(mainMap.get("humidity")));
        }

        // wind
        if (resp.get("wind") instanceof Map<?, ?> windMap) {
            vo.setWindSpeed(asDouble(windMap.get("speed")));
            vo.setWindDeg(asInteger(windMap.get("deg")));
        }

        return vo;
    }

    /**
     * 请求地址示例:
     * http://api.tianditu.gov.cn/v2/search?
     * postStr={"keyWord":"北京大学","level":12,"mapBound":"116.02524,39.83833,116.65592,39.99185","queryType":1,"start":0,"count":10}&
     * type=query&
     * tk=您的密钥
     *
     * 检索结果示例:
     * {
     *     "count": 1862,
     *     "resultType": 1,
     *     "prompt": [
     *         {
     *             "type": 4,
     *             "admins": [
     *                 {
     *                     "adminName": "北京市",
     *                     "adminCode": 156110000
     *                 }
     *             ]
     *         }
     *     ],
     *     "pois": [
     *         {
     *             "eaddress": "",
     *             "address": "颐和园路5号北京大学",
     *             "provinceCode": "156110000",
     *             "county": "海淀区",
     *             "typeName": "教学楼",
     *             "source": "0",
     *             "lonlat": "116.302202,39.993935",
     *             "typeCode": "160106",
     *             "ename": "",
     *             "countyCode": "156110108",
     *             "province": "北京市",
     *             "phone": "",
     *             "poiType": "101",
     *             "name": "北京大学均斋",
     *             "hotPointID": "845CF755916B3141"
     *         },
     *         {
     *             "eaddress": "",
     *             "address": "颐和园路5",
     *             "provinceCode": "156110000",
     *             "county": "海淀区",
     *             "typeName": "教育",
     *             "source": "0",
     *             "lonlat": "116.298302,39.993238",
     *             "typeCode": "160100",
     *             "ename": "",
     *             "countyCode": "156110108",
     *             "province": "北京市",
     *             "phone": "010-62752114",
     *             "poiType": "101",
     *             "name": "北京大学西门",
     *             "hotPointID": "674D0596EB81FBC0"
     *         }
     *     ],
     *     "lineData": [],
     *     "status": {
     *         "cndesc": "服务正常",
     *         "infocode": 1000
     *     },
     *     "keyWord": "北京大学"
     * }
     *
     * 返回信息码
     * 返回码	英文描述	定义	常见原因
     * 1000	OK	服务正常	服务请求正常
     * 2001	Parameter Invalid	请求参数错误	请求参数拼写错误
     * 2002	Parameter formal error	请求参数格式错误	请求参数不符合Json标准
     * 2003	Parameter missing	缺少必填参数	缺少接口中要求的必填参数
     * 2004	Parameter wrong value	枚举值错误	参数枚举值错误
     * 2005	Parameter wrong latlon	经纬度数据错误	传入的经纬度数据错误
     * 2006	Parameter latlon slop over	经纬度越界	传入的经纬度数据量超过20个点
     * 2007	Parameter count slop over	请求数据量溢出	传入的start和count数据问题 或 总数据条数超过500条!
     * 3000	Server error	服务器出错	后台服务器异常出错
     * 3001	No data found	没有找到数据	未找到任何结果
     * prompt提示示例
     * 例：当Type=1时，会给出一个 admin 一个keyword 还有admincode，此时一般的提示为“是否在XXX搜索名称含XXX的结果”
     * 当Type = 2时，会给出一个 admin 一个keyword 还有admincode， 此时一般提示为“在XXX没有搜索到相关的结果”
     * 当Type = 2时，会给出一个 admin 一个keyword 还有admincode， 此时一般提示为“在XXX没有搜索到相关的结果”
     *
     * @param poiSearchQuery 查询参数
     * @return
     */
    @Override
    public PoiSearchResultVO doPoiSearchQuery(PoiSearchQuery poiSearchQuery) {
        if (poiSearchQuery == null) {
            throw new BusinessException("请求参数不能为空");
        }
        if (poiSearchQuery.getKeyWord() == null || poiSearchQuery.getKeyWord().trim().isEmpty()) {
            throw new BusinessException("keyWord 不能为空");
        }

        GeoServiceConfig.TdtConfig.PoiSearchConfig defaultCfg = geoServiceConfig.getTdt().getPoiSearch();
        PoiSearchQuery requestQuery = PoiSearchQuery.builder()
                .keyWord(poiSearchQuery.getKeyWord())
                .mapBound(poiSearchQuery.getMapBound() != null && !poiSearchQuery.getMapBound().trim().isEmpty()
                        ? poiSearchQuery.getMapBound()
                        : "-180,-90,180,90")
                .level(poiSearchQuery.getLevel() != null ? poiSearchQuery.getLevel() : 12)
                .specify(poiSearchQuery.getSpecify())
                .queryType(poiSearchQuery.getQueryType() != null ? poiSearchQuery.getQueryType() : defaultCfg.getQueryType())
                .start(poiSearchQuery.getStart() != null ? poiSearchQuery.getStart() : defaultCfg.getStart())
                .count(poiSearchQuery.getCount() != null ? poiSearchQuery.getCount() : defaultCfg.getCount())
                .dataTypes(poiSearchQuery.getDataTypes())
                .show(poiSearchQuery.getShow() != null ? poiSearchQuery.getShow() : defaultCfg.getShow())
                .build();

        // 注意：postStr 是 JSON，包含花括号。这里仅对 queryParam 做一次编码，并避免模板展开/二次编码。
        String postStrJson = buildPostStr(requestQuery);
        String postStrEncoded = UriUtils.encodeQueryParam(postStrJson, StandardCharsets.UTF_8);
        String url = geoServiceConfig.getTdt().getPoiSearch().getUrl()
                + "?postStr=" + postStrEncoded
                + "&type=query"
                + "&tk=" + geoServiceConfig.getTdt().getKey();
        log.info("Calling TianDiTu POI search service");

        Map<String, Object> resp = getTdtMap(url);

        if (resp == null || resp.isEmpty()) {
            throw new BusinessException("天地图服务返回为空");
        }

        int infocode = handleTdtInfoCode(resp);
        if (infocode == 3001) {
            PoiSearchResultVO empty = new PoiSearchResultVO();
            empty.setTotal(0);
            empty.setPageNo(requestQuery.getStart());
            empty.setPageSize(requestQuery.getCount());
            empty.setRows(Collections.emptyList());
            return empty;
        }

        Integer total = asInteger(resp.get("count"));
        List<PoiSearchInfoVO> rows = parsePois(resp.get("pois"));

        PoiSearchResultVO result = new PoiSearchResultVO();
        result.setTotal(total != null ? total : 0);
        result.setPageNo(requestQuery.getStart());
        result.setPageSize(requestQuery.getCount());
        result.setRows(rows);
        return result;
    }

    private Mono<Map<String, Object>> handleTdtResponse(ClientResponse response) {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(new org.springframework.core.ParameterizedTypeReference<Map<String, Object>>() {});
        }
        return response.bodyToMono(String.class)
                .defaultIfEmpty("")
                .flatMap(body -> {
                    String msg = "天地图请求失败: HTTP " + response.statusCode().value()
                            + (body.isBlank() ? "" : (", body=" + body));
                    log.error(msg);
                    return Mono.error(new BusinessException(response.statusCode().value(), msg));
                });
    }

    /** Keep credential-bearing request URIs out of exception messages and logs. */
    private Map<String, Object> getTdtMap(String credentialBearingUrl) {
        try {
            return geoServiceWebClient.get()
                    .uri(URI.create(credentialBearingUrl))
                    .exchangeToMono(this::handleTdtResponse)
                    .block();
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.error("天地图请求失败, failureType={}", e.getClass().getSimpleName());
            throw new BusinessException(502, "天地图服务请求失败");
        }
    }

    /**
     * 构建天地图 v2/search postStr 参数
     */
    private String buildPostStr(PoiSearchQuery query) {
        try {
            // Map.of(...) 不允许 value 为 null，这里用可变 Map 并仅写入非空可选字段
            Map<String, Object> post = new LinkedHashMap<>();
            post.put("keyWord", query.getKeyWord());
            post.put("level", query.getLevel());
            post.put("mapBound", query.getMapBound());
            post.put("queryType", query.getQueryType());
            post.put("start", query.getStart());
            post.put("count", query.getCount());
            post.put("show", query.getShow());

            if (query.getSpecify() != null && !query.getSpecify().trim().isEmpty()) {
                post.put("specify", query.getSpecify());
            }
            if (query.getDataTypes() != null && !query.getDataTypes().trim().isEmpty()) {
                post.put("dataTypes", query.getDataTypes());
            }

            return objectMapper.writeValueAsString(post);
        } catch (JsonProcessingException e) {
            throw new BusinessException("构建天地图检索参数失败", e);
        }
    }

    /**
     * 处理天地图返回信息码（建议统一出口）
     *
     * @return infocode
     */
    private int handleTdtInfoCode(Map<?, ?> resp) {
        Object statusObj = resp.get("status");
        if (!(statusObj instanceof Map<?, ?> status)) {
            throw new BusinessException("天地图服务返回缺少 status 字段");
        }

        Integer infocode = asInteger(status.get("infocode"));
        String cndesc = status.get("cndesc") != null ? String.valueOf(status.get("cndesc")) : "";
        if (infocode == null) {
            throw new BusinessException("天地图服务返回缺少 infocode");
        }

        // 1000 OK
        if (infocode == 1000) {
            return infocode;
        }

        // 3001 无数据：由调用方决定返回空结果还是报错
        if (infocode == 3001) {
            return infocode;
        }

        // 200x 参数类错误、3000 服务错误等
        String msg = switch (infocode) {
            case 2001 -> "请求参数错误(2001)";
            case 2002 -> "请求参数格式错误(2002)";
            case 2003 -> "缺少必填参数(2003)";
            case 2004 -> "枚举值错误(2004)";
            case 2005 -> "经纬度数据错误(2005)";
            case 2006 -> "经纬度越界/点数溢出(2006)";
            case 2007 -> "请求数据量溢出(2007)";
            case 3000 -> "天地图服务异常(3000)";
            default -> "天地图服务错误(" + infocode + ")";
        };

        String detail = cndesc != null && !cndesc.isBlank() ? (" - " + cndesc) : "";
        int httpLikeCode = (infocode >= 2000 && infocode < 3000) ? 400 : 500;
        throw new BusinessException(httpLikeCode, msg + detail);
    }

    private Integer asInteger(Object value) {
        if (value == null) return null;
        if (value instanceof Integer i) return i;
        if (value instanceof Number n) return n.intValue();
        try {
            return Integer.parseInt(String.valueOf(value));
        } catch (Exception ignored) {
            return null;
        }
    }

    private Long asLong(Object value) {
        if (value == null) return null;
        if (value instanceof Long l) return l;
        if (value instanceof Number n) return n.longValue();
        try {
            return Long.parseLong(String.valueOf(value));
        } catch (Exception ignored) {
            return null;
        }
    }

    private Double asDouble(Object value) {
        if (value == null) return null;
        if (value instanceof Double d) return d;
        if (value instanceof Number n) return n.doubleValue();
        try {
            return Double.parseDouble(String.valueOf(value));
        } catch (Exception ignored) {
            return null;
        }
    }

    private List<PoiSearchInfoVO> parsePois(Object poisObj) {
        if (!(poisObj instanceof List<?> list) || list.isEmpty()) {
            return Collections.emptyList();
        }
        List<PoiSearchInfoVO> rows = new ArrayList<>(list.size());
        for (Object item : list) {
            if (item instanceof Map<?, ?> map) {
                PoiSearchInfoVO vo = objectMapper.convertValue(map, PoiSearchInfoVO.class);
                rows.add(vo);
            }
        }
        return rows;

    }
}
