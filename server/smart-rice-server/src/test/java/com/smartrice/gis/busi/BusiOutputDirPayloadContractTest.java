package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * TDD：Facade start payload 须下发绝对 outputDir（由 Java upload-temp-dir 推导）。
 */
class BusiOutputDirPayloadContractTest {

    @Test
    void rgbStrategy_start_puts_outputDir() throws Exception {
        String src = readFacade("RgbAlgorithmStrategy.java");
        assertTrue(src.contains("\"outputDir\""), "RGB start 须 put outputDir");
        assertTrue(src.contains("BusiPrescriptionArtifactPaths.outputDir")
                        || src.contains("outputDir("),
                "须用 ArtifactPaths 推导 outputDir");
    }

    @Test
    void satelliteStrategy_start_puts_outputDir() throws Exception {
        String src = readFacade("SatelliteAlgorithmStrategy.java");
        assertTrue(src.contains("\"outputDir\""), "卫星 start 须 put outputDir");
        assertTrue(src.contains("BusiPrescriptionArtifactPaths.outputDir")
                        || src.contains("outputDir("),
                "须用 ArtifactPaths 推导 outputDir");
    }

    @Test
    void uavStrategy_start_puts_outputDir() throws Exception {
        String src = readFacade("UavAlgorithmStrategy.java");
        assertTrue(src.contains("\"outputDir\""), "UAV start 须 put outputDir");
        assertTrue(src.contains("BusiPrescriptionArtifactPaths.outputDir")
                        || src.contains("outputDir("),
                "须用 ArtifactPaths 推导 outputDir");
    }

    private static String readFacade(String fileName) throws Exception {
        Path root = locateBusinessModule();
        Path f = root.resolve("src/main/java/com/smartrice/gis/algorithm/facade").resolve(fileName);
        assertTrue(Files.isRegularFile(f), "missing " + f);
        return Files.readString(f, StandardCharsets.UTF_8);
    }

    private static Path locateBusinessModule() {
        Path cwd = Path.of("").toAbsolutePath().normalize();
        Path[] candidates = {
                cwd.resolve("smart-rice-business"),
                cwd.resolve("../smart-rice-business"),
                cwd.resolve("CODE/server/smart-rice-business"),
        };
        for (Path p : candidates) {
            if (Files.isDirectory(p.resolve("src/main/java"))) {
                return p.normalize();
            }
        }
        fail("无法定位 smart-rice-business cwd=" + cwd);
        return cwd;
    }
}
