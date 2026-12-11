package com.smartrice.gis.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

/**
 * Web配置类
 */
@Component
@ConfigurationProperties(prefix = "web")
@Data
public class WebConfig {
    
    /**
     * 前端配置
     */
    private FrontConfig front = new FrontConfig();
    
    /**
     * 前端配置类
     */
    @Data
    public static class FrontConfig {
        /**
         * 前端基础URL
         */
        private String baseUrl;

        /**
         * 土壤详情页面路径（如 /m/field/detail）
         */
        private String soilDetailPath = "/m/field/detail";

        /**
         * 拼装田块移动详情页 URL（供扫码二维码使用）
         */
        public String buildSoilFieldDetailUrl(Long fieldId) {
            if (fieldId == null || baseUrl == null || baseUrl.isBlank()) {
                return "";
            }
            String base = baseUrl.trim().replaceAll("/+$", "");
            String path = (soilDetailPath == null || soilDetailPath.isBlank())
                    ? "/m/field/detail"
                    : soilDetailPath.trim();
            if (!path.startsWith("/")) {
                path = "/" + path;
            }
            if (path.endsWith("/")) {
                path = path.substring(0, path.length() - 1);
            }
            return base + path + "?fieldId=" + fieldId;
        }
    }
}
