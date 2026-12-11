package com.smartrice.gis.config;

import cn.hutool.core.lang.Snowflake;
import cn.hutool.core.util.IdUtil;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * @author Smart Rice Team
 * @version 1.0
 * @createTime 2025-05-05-18:23
 * @description 雪花算法ID生成器配置
 */
@Data
@AllArgsConstructor
@NoArgsConstructor
@Configuration
@ConfigurationProperties(prefix = "hutool")
public class HuToolConfig {

    @Value("${hutool.snowflake.workerId:1}")
    private long workerId;
    @Value("${hutool.snowflake.dataCenterId:1}")
    private long dataCenterId;


    @Bean
    public Snowflake createSnowflakeIdGenerator() {
        System.out.println("dataCenterId::" + this.dataCenterId + "workerId::" + this.workerId);
        //参数1为终端ID
        //参数2为数据中心ID
        return IdUtil.getSnowflake(this.workerId, this.dataCenterId);
    }

}
