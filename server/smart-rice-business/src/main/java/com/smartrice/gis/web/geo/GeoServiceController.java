package com.smartrice.gis.web.geo;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.geoService.DistrictQuery;
import com.smartrice.gis.models.bo.geoService.DriverPlaningQuery;
import com.smartrice.gis.models.bo.geoService.PoiSearchQuery;
import com.smartrice.gis.models.bo.geoService.WeatherQuery;
import com.smartrice.gis.models.enums.DriverPlaningStyleEnum;
import com.smartrice.gis.models.vo.*;
import com.smartrice.gis.service.IGeoService;
import jakarta.annotation.Resource;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import org.springframework.core.io.ClassPathResource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.io.InputStream;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;


/**
 * POI检索服务
 */
@RestController
@RequestMapping(value = "/geo-service")
public class GeoServiceController {
    @Resource(name = "tdtGeoServiceImpl")
    private IGeoService geoService;

    @Resource
    private ObjectMapper objectMapper;

    /**
     * 行政区划
     */
    @PostMapping(value = "/district-search")
    public Result<DistrictInfoVO> district(
            @RequestBody @NotNull(message = "请求参数不能为空") @Validated DistrictQuery districtQuery) {
        DistrictInfoVO resultData = geoService.doDistrictQuery(districtQuery);
        return Result.success(resultData);
    }

    /**
     * 行政区划树（本地资源）
     * 返回 server/resources/district_tree.json
     */
    @GetMapping(value = "/district-tree")
    public Result<Object> districtTree() {
        try {
            ClassPathResource resource = new ClassPathResource("district_tree.json");
            if (!resource.exists()) {
                throw new BusinessException("district_tree.json 不存在");
            }
            try (InputStream in = resource.getInputStream()) {
                Object data = objectMapper.readValue(in, Object.class);
                return Result.success(data);
            }
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            throw new BusinessException("读取行政区划树失败", e);
        }
    }


    /**
     * Poi检索
     */
    @PostMapping(value = "/poi-search")
    public Result<PoiSearchResultVO> poiSearch(
            @RequestBody @NotNull(message = "请求参数不能为空") PoiSearchQuery poiSearchQuery) {
        PoiSearchResultVO data = geoService.doPoiSearchQuery(poiSearchQuery);
        return Result.success(data);
    }

    /**
     * 地理编码
     */
    @PostMapping(value = "/geocoding")
    public Result<GeocodingInfoVO> geocoding(
            @RequestParam(value = "keyWord") @NotEmpty(message = "请求参数不能为空") String keyWord) {
        GeocodingInfoVO geocodingInfoVO = geoService.doGeocoding(keyWord);
        return Result.success(geocodingInfoVO);
    }

    /**
     * 逆地理编码
     */
    @PostMapping(value = "/reverse-geocoding")
    public Result<ReverseGeocodingInfoVO> reverseGeocoding(
            @RequestParam(value = "longitude") @NotNull(message = "请求参数不能为空") Double longitude,
            @RequestParam(value = "latitude") @NotNull(message = "请求参数不能为空") Double latitude) {
        ReverseGeocodingInfoVO geocodingInfoVO = geoService.doReverseGeocoding(longitude, latitude);
        return Result.success(geocodingInfoVO);
    }

    /**
     * 驾车路径规划
     */
    @PostMapping("/driver-route-planing")
    public Result<Map<String, Object>> getDriverPlaning(
            @Validated @NotNull(message = "请求参数不能为空") @RequestBody DriverPlaningQuery geoCoderBo) {
        //起始点
        String orig = geoCoderBo.getOrig();
        //途经点
        String mid = geoCoderBo.getMid();
        //终点
        String dest = geoCoderBo.getDest();
        //路线类型 (默认0)
        String style = Optional.ofNullable(geoCoderBo.getStyle()).orElse(DriverPlaningQuery.DEFAULT_STYLE);
        //校验路线类型是否合法
        if (Objects.isNull(DriverPlaningStyleEnum.getByCode(style))) {
            throw new BusinessException("路线类型错误");
        }
        //调用天地图api
        Map<String, Object> resultMap = geoService.doDriverRoutePlaning(orig, mid, dest, style);
        return Result.success(resultMap);
    }

    /**
     * 查询城市天气信息
     */
    @GetMapping("/weather")
    public Result<WeatherInfoVO> weather(@Validated @NotNull(message = "请求参数不能为空") WeatherQuery weatherQuery) {
        WeatherInfoVO weatherInfoVO = geoService.doWeatherQuery(weatherQuery);
        return Result.success(weatherInfoVO);
    }
}
