package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * TDD：卫星详情不得再抛「RGB 模式请使用 WMS…」误导文案；源码契约。
 */
class BusiArtifactRenderTilesSatelliteContractTest {

    @Test
    void renderTilesMeta_message_not_rgb_only_and_covers_satellite() throws Exception {
        Path root = locateBusinessModule();
        Path impl = root.resolve(
                "src/main/java/com/smartrice/gis/service/busi/impl/BusiPrescriptionArtifactServiceImpl.java");
        assertTrue(Files.isRegularFile(impl), "missing " + impl);
        String src = Files.readString(impl, StandardCharsets.UTF_8);
        assertFalse(src.contains("RGB 模式请使用 WMS 图层查看处方"),
                "不得再使用仅 RGB 文案（卫星也会打到此接口）");
        assertTrue(src.contains("\"satellite\""), "须显式覆盖 satellite 模式");
        assertTrue(src.contains("请使用 WMS 图层查看处方"), "须提示走 WMS");
    }

    private static Path locateBusinessModule() {
        Path cwd = Path.of("").toAbsolutePath().normalize();
        Path[] candidates = {
                cwd.resolve("smart-rice-business"),
                cwd.resolve("CODE/server/smart-rice-business"),
                cwd.getParent() != null ? cwd.getParent().resolve("smart-rice-business") : null,
                cwd.resolve("../smart-rice-business"),
        };
        for (Path p : candidates) {
            if (p != null && Files.isDirectory(p.resolve("src/main/java"))) {
                return p.normalize();
            }
        }
        // surefire 常在 smart-rice-server 模块目录
        Path fromServer = cwd.resolve("../smart-rice-business").normalize();
        if (Files.isDirectory(fromServer.resolve("src/main/java"))) {
            return fromServer;
        }
        fail("无法定位 smart-rice-business，cwd=" + cwd);
        return cwd;
    }
}
