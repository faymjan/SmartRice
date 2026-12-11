package com.smartrice.gis;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(scanBasePackages = "com.smartrice.gis")
@EnableCaching
@EnableScheduling
public class SRCMCSPServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(SRCMCSPServerApplication.class, args);
    }

}
