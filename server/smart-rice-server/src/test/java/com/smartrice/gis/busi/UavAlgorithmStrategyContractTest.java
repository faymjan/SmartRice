package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * U2 TDD：UavAlgorithmStrategy start payload 契约。
 */
class UavAlgorithmStrategyContractTest {

    @Test
    void uavStrategy_start_puts_outputDir_uploadMode_and_paths() throws Exception {
        String src = readStrategy();
        assertTrue(src.contains("\"outputDir\""), "start 须 put outputDir");
        assertTrue(src.contains("\"uploadMode\""), "start 须 put uploadMode");
        assertTrue(src.contains("\"imagePath\""), "multi_band 须 put imagePath");
        assertTrue(src.contains("\"bandPaths\""), "single_band 须 put bandPaths");
        assertTrue(src.contains("BusiPrescriptionArtifactPaths.outputDir")
                        || src.contains("outputDir("),
                "须用 ArtifactPaths 推导 outputDir");
    }

    @Test
    void uavStrategy_onSucceeded_usesAssembler() throws Exception {
        String src = readStrategy();
        assertTrue(src.contains("BusiUavSuccessAssembler"),
                "succeeded 须使用 BusiUavSuccessAssembler");
        assertTrue(src.contains("setArtifactManifest") || src.contains("artifactManifest"),
                "须回写 artifactManifest");
        assertTrue(src.contains("patch.setErrorMessage(\"\")"),
                "retry start/success must clear stale terminal errors");
    }

    @Test
    void facade_allowsUavMultispectral() throws Exception {
        Path facade = locateBusinessModule().resolve(
                "src/main/java/com/smartrice/gis/algorithm/facade/BusiAlgorithmFacadeImpl.java");
        assertTrue(Files.isRegularFile(facade), "missing " + facade);
        String src = Files.readString(facade, StandardCharsets.UTF_8);
        assertTrue(src.contains("BusiAlgorithmModeEnum.UAV_MULTISPECTRAL"),
                "Facade 须放行 UAV generate");
        assertFalse(src.contains("无人机模式暂缓"),
                "不得再拒绝 UAV");
    }

    private static String readStrategy() throws Exception {
        Path strategy = locateBusinessModule().resolve(
                "src/main/java/com/smartrice/gis/algorithm/facade/UavAlgorithmStrategy.java");
        assertTrue(Files.isRegularFile(strategy), "missing " + strategy);
        return Files.readString(strategy, StandardCharsets.UTF_8);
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
