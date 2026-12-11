package com.smartrice.gis.config;


import io.netty.channel.ChannelOption;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

import java.time.Duration;
import java.util.Map;

/**
 * 地理服务配置
 */
@Slf4j
@Component
@ConfigurationProperties(prefix = "geo-service")
@Data
public class GeoServiceConfig {

    /** Third-party geo/weather connection deadline. */
    private int connectTimeoutMs = 5_000;

    /** Third-party geo/weather response deadline. */
    private int readTimeoutMs = 15_000;

    /**
     * 天地图配置
     */
    private TdtConfig tdt = new TdtConfig();

    /**
     * OpenWeather配置
     */
    private OpenWeatherConfig openweather = new OpenWeatherConfig();

    /**
     * 天地图配置类
     */
    @Data
    public static class TdtConfig {
        /**
         * 接口key
         */
        private String key;

        /**
         * POI搜索配置
         */
        private PoiSearchConfig poiSearch = new PoiSearchConfig();

        /**
         * 地理编码配置
         */
        private GeocodingConfig geocoding = new GeocodingConfig();

        /**
         * 逆地理编码配置
         */
        private ReverseGeocodingConfig reverseGeocoding = new ReverseGeocodingConfig();

        /**
         * 驾车规划配置
         */
        private DrivingRouteConfig drivingRoute = new DrivingRouteConfig();

        /**
         * 行政区划配置
         */
        private DistrictConfig district = new DistrictConfig();

        /**
         * POI搜索配置类
         */
        @Data
        public static class PoiSearchConfig {
            /**
             * 请求基础路径
             */
            private String url;

            /**
             * 查询类型：1:普通搜索（含地铁公交） 7：地名搜索
             */
            private Integer queryType = 7;

            /**
             * 返回结果起始位（用于分页和缓存）默认0, 0-300
             */
            private Integer start = 0;

            /**
             * 返回的结果数量（用于分页和缓存）, 1-300
             */
            private Integer count = 300;

            /**
             * 显示模式：1-返回基本poi信息；2-返回详细poi信息
             */
            private Integer show = 1;
        }

        /**
         * 地理编码配置类
         */
        @Data
        public static class GeocodingConfig {
            /**
             * 请求基础地址
             */
            private String url;
        }

        /**
         * 逆地理编码配置类
         */
        @Data
        public static class ReverseGeocodingConfig {
            /**
             * 逆地理编码请求基础地址
             */
            private String url;
        }

        /**
         * 驾车规划配置类
         */
        @Data
        public static class DrivingRouteConfig {
            /**
             * 驾车规划请求基础地址
             */
            private String url;
        }

        /**
         * 行政区划配置类
         */
        @Data
        public static class DistrictConfig {
            /**
             * 行政区划请求基础地址
             */
            private String url;
        }
    }

    /**
     * OpenWeather配置类
     */
    @Data
    public static class OpenWeatherConfig {
        /**
         * API密钥
         */
        private String key;

        /**
         * 天气配置
         */
        private WeatherConfig weather = new WeatherConfig();

        /**
         * 天气配置类
         */
        @Data
        public static class WeatherConfig {
            /**
             * 天气API请求基础地址
             */
            private String url;

            /**
             * 温度单位（metric:摄氏度, imperial:华氏度, standard:开尔文）
             */
            private String units;

            /**
             * 语言设置
             */
            private String lang;

            /**
             * 城市名称
             */
            private String q;
        }
    }

    /**
     * geo-service WebClient
     */
    @Bean(value = "geoServiceWebClient")
    public WebClient geoServiceWebClient() {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, Math.max(1_000, connectTimeoutMs))
                .responseTimeout(Duration.ofMillis(Math.max(1_000, readTimeoutMs)));
        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .baseUrl(tdt.getPoiSearch().getUrl())
                .defaultHeader(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
                .defaultUriVariables(Map.of("tk", tdt.getKey()))
                .build();
    }
}
