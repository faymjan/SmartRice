package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExternalIoTimeoutContractTest {

    @Test
    void geoAndWeatherWebClientHasBoundedConnectAndResponseTimeouts() throws Exception {
        String source = readBusiness("config/GeoServiceConfig.java");
        String yaml = Files.readString(Path.of("src/main/resources/application.yml"), StandardCharsets.UTF_8);

        assertTrue(source.contains("ChannelOption.CONNECT_TIMEOUT_MILLIS"));
        assertTrue(source.contains("responseTimeout(Duration.ofMillis"));
        assertTrue(source.contains("ReactorClientHttpConnector"));
        assertTrue(yaml.contains("GEO_SERVICE_CONNECT_TIMEOUT_MS:5000"));
        assertTrue(yaml.contains("GEO_SERVICE_READ_TIMEOUT_MS:15000"));
    }

    @Test
    void objectStorageClientsHaveBoundedPoolSocketAttemptAndTotalTimeouts() throws Exception {
        String source = Files.readString(Path.of("../smart-rice-system/src/main/java/com/smartrice/gis/config/AwsS3Config.java"),
                StandardCharsets.UTF_8);
        String yaml = Files.readString(Path.of("src/main/resources/application.yml"), StandardCharsets.UTF_8);

        assertTrue(source.contains("connectionAcquisitionTimeout"));
        assertTrue(source.contains("socketTimeout"));
        assertTrue(source.contains("readTimeout"));
        assertTrue(source.contains("writeTimeout"));
        assertTrue(source.contains("apiCallAttemptTimeout"));
        assertTrue(source.contains("apiCallTimeout"));
        assertTrue(source.contains(".forcePathStyle(true)"));
        assertTrue(source.contains("pathStyleAccessEnabled(true)"));
        assertTrue(yaml.contains("OBJECT_STORAGE_API_CALL_ATTEMPT_TIMEOUT_MS:600000"));
        assertTrue(yaml.contains("OBJECT_STORAGE_API_CALL_TIMEOUT_MS:1800000"));
    }

    private static String readBusiness(String relative) throws Exception {
        return Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis", relative),
                StandardCharsets.UTF_8);
    }
}
