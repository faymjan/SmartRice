package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * TDD：upload-temp-dir 提升到 rice-algorithms 根节点，供各算法模块共用。
 */
class RiceAlgorithmsUploadTempDirContractTest {

    @Test
    void applicationYml_uploadTempDir_is_under_rice_algorithms_root() throws Exception {
        Path yml = locateServerResources().resolve("application.yml");
        assertTrue(Files.isRegularFile(yml), "missing " + yml);
        String src = Files.readString(yml, StandardCharsets.UTF_8);
        assertTrue(src.contains("rice-algorithms:"), "须有 rice-algorithms 根");
        // 根节点键（允许注释同行）
        assertTrue(src.matches("(?s).*\\nrice-algorithms:[\\s\\S]*?\\n\\s*upload-temp-dir:\\s*.+"),
                "upload-temp-dir 须挂在 rice-algorithms 根下");
        // 不再作为 prescription 专属唯一来源（允许兼容残留，但根必须存在）
        int rootIdx = src.indexOf("rice-algorithms:");
        int prescIdx = src.indexOf("\n  prescription:", rootIdx);
        assertTrue(rootIdx >= 0 && prescIdx > rootIdx);
        String beforePrescription = src.substring(rootIdx, prescIdx);
        assertTrue(beforePrescription.contains("upload-temp-dir:"),
                "upload-temp-dir 须出现在 prescription 段之前（根级）");
    }

    @Test
    void riceAlgorithmsConfig_hasRootUploadTempDir_andPropagates() throws Exception {
        Path cfg = locateBusinessModule().resolve(
                "src/main/java/com/smartrice/gis/config/RiceAlgorithmsConfig.java");
        assertTrue(Files.isRegularFile(cfg), "missing " + cfg);
        String src = Files.readString(cfg, StandardCharsets.UTF_8);
        assertTrue(src.contains("uploadTempDir"), "根配置须有 uploadTempDir");
        assertTrue(src.contains("applySharedDefaults"), "须在 applySharedDefaults 中向子模块传播");
        assertTrue(src.contains("prescription.setUploadTempDir")
                        || src.contains("setUploadTempDir(uploadTempDir"),
                "须把根 uploadTempDir 同步到 prescription");
    }

    private static Path locateServerResources() {
        Path cwd = Path.of("").toAbsolutePath().normalize();
        Path[] candidates = {
                cwd.resolve("smart-rice-server/src/main/resources"),
                cwd.resolve("CODE/server/smart-rice-server/src/main/resources"),
                cwd.resolve("../smart-rice-server/src/main/resources"),
                cwd.resolve("src/main/resources"),
        };
        for (Path p : candidates) {
            if (Files.isRegularFile(p.resolve("application.yml"))) {
                return p.normalize();
            }
        }
        fail("无法定位 smart-rice-server resources，cwd=" + cwd);
        return cwd;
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
        fail("无法定位 smart-rice-business，cwd=" + cwd);
        return cwd;
    }
}
