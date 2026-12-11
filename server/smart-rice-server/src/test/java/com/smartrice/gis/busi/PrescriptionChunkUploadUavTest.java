package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * U1 TDD：UAV 分片上传须支持 fileRole 与 single_band 波段路径。
 */
class PrescriptionChunkUploadUavTest {

    @Test
    void chunkService_allowsUavModeAndFileRole() throws Exception {
        String impl = read("service/impl/PrescriptionChunkUploadServiceImpl.java");
        assertTrue(impl.contains("UAV_MULTISPECTRAL"), "须允许 UAV 分片上传");
        assertTrue(impl.contains("resolveFileRole"), "须解析 fileRole");
        assertTrue(impl.contains("mergedPathForRole"), "须按 fileRole 合并到不同路径");
        assertTrue(impl.contains("inputBandPath"), "single_band 须落到 input/{role}.tif");
        assertTrue(impl.contains("chunksDir(Long taskId, String fileRole)"),
                "分片目录须按 fileRole 隔离");
    }

    @Test
    void sessionStore_keysActiveSessionByTaskAndFileRole() throws Exception {
        String store = read("service/impl/PrescriptionChunkUploadSessionStore.java");
        assertTrue(store.contains("fileRole"), "session 须持久化 fileRole");
        assertTrue(store.contains("taskId + \":\"") || store.contains("+ \":\" + role"),
                "active session key 须含 taskId:fileRole");
        assertTrue(store.contains("findActiveByTaskId(Long taskId, String fileRole)"),
                "须支持按 fileRole 查 active session");
    }

    @Test
    void chunkInitBo_exposesFileRole() throws Exception {
        String bo = read("models/bo/prescription/PrescriptionChunkInitBO.java");
        assertTrue(bo.contains("fileRole"), "init BO 须含 fileRole");
    }

    @Test
    void artifactPaths_exposesUavInputLayout() throws Exception {
        String paths = read("service/busi/BusiPrescriptionArtifactPaths.java");
        assertTrue(paths.contains("mergedImagePath"), "multi_band 主影像路径");
        assertTrue(paths.contains("inputBandPath"), "single_band 波段路径");
        assertTrue(paths.contains("INPUT_DIR"), "须定义 input 子目录");
    }

    private static String read(String relativePath) throws Exception {
        Path file = locateBusinessModule().resolve("src/main/java/com/smartrice/gis").resolve(relativePath);
        assertTrue(Files.isRegularFile(file), "missing " + file);
        return Files.readString(file, StandardCharsets.UTF_8);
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
