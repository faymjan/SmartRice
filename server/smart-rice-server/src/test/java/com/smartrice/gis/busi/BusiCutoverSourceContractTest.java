package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/**
 * T1/B1 源码契约：COG 主写 busi；旧 generate 返回 410。
 */
class BusiCutoverSourceContractTest {

    private static Path locateModuleRoot() {
        Path cwd = Path.of("").toAbsolutePath();
        Path candidate = cwd.resolve("smart-rice-business");
        if (Files.isDirectory(candidate)) {
            return candidate;
        }
        Path parent = cwd.getParent();
        if (parent != null) {
            candidate = parent.resolve("CODE/server/smart-rice-business");
            if (Files.isDirectory(candidate)) {
                return candidate;
            }
            candidate = cwd.resolve("CODE/server/smart-rice-business");
            if (Files.isDirectory(candidate)) {
                return candidate;
            }
        }
        // surefire cwd = smart-rice-server
        return cwd.resolve("../smart-rice-business").normalize();
    }

    private static String read(Path file) throws Exception {
        return Files.readString(file, StandardCharsets.UTF_8);
    }

    @Test
    void cogTransferService_doesNotUseLegacyMapper() throws Exception {
        Path impl = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/service/impl/CogTransferTaskServiceImpl.java");
        assertTrue(Files.isRegularFile(impl), "missing " + impl);
        String src = read(impl);
        assertFalse(src.contains("CogTransferTaskMapper"),
                "T1: CogTransferTaskServiceImpl must not use CogTransferTaskMapper");
        assertTrue(src.contains("BusiPrescriptionTaskMapper"),
                "T1: must write via BusiPrescriptionTaskMapper");
        assertTrue(src.contains("cog_transfer") || src.contains("setCogTransfer") || src.contains("getCogTransfer"),
                "T1: must touch cog_transfer JSONB");
    }

    @Test
    void legacyPrescriptionTaskController_removed() throws Exception {
        Path ctrl = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/web/business/PrescriptionTaskController.java");
        assertFalse(Files.isRegularFile(ctrl),
                "方案①: PrescriptionTaskController must be deleted after busi cutover");
    }

    @Test
    void busiController_exposesAoiEndpoints() throws Exception {
        Path ctrl = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/web/business/busi/BusiPrescriptionTaskController.java");
        assertTrue(Files.isRegularFile(ctrl), "missing " + ctrl);
        String src = read(ctrl);
        assertTrue(src.contains("/aoi/from-fields"));
        assertTrue(src.contains("/fields/query-by-bbox"));
    }

    @Test
    void archiveService_usesArchiveManifestNotLegacyTable() throws Exception {
        Path impl = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/service/impl/PrescriptionArchiveTaskServiceImpl.java");
        assertTrue(Files.isRegularFile(impl), "missing " + impl);
        String src = read(impl);
        assertFalse(src.contains("PrescriptionArchiveTaskMapper"),
                "归档不得再依赖 PrescriptionArchiveTaskMapper");
        assertFalse(src.contains("throw new BusinessException(410"),
                "retry/cancel 不得再抛 410");
        assertTrue(src.contains("archive_manifest") || src.contains("setArchiveManifest"),
                "须读写 archive_manifest");
        assertTrue(src.contains("@Scheduled"),
                "须恢复定时扫描");
        assertTrue(src.contains("STATUS_PENDING"),
                "须处理 pending 状态机");
    }

    @Test
    void facade_allowsUavAndSatellite() throws Exception {
        Path facade = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/algorithm/facade/BusiAlgorithmFacadeImpl.java");
        assertTrue(Files.isRegularFile(facade), "missing " + facade);
        String src = read(facade);
        assertTrue(src.contains("BusiAlgorithmModeEnum.SATELLITE"),
                "Facade 须放行卫星 generate");
        assertTrue(src.contains("BusiAlgorithmModeEnum.UAV_MULTISPECTRAL"),
                "Facade 须放行 UAV generate");
        assertFalse(src.contains("无人机模式暂缓"),
                "不得再拒绝 UAV");
        assertFalse(src.contains("当前仅支持 RGB 消息化生成"),
                "不得再使用仅 RGB 拒绝文案");
    }

    @Test
    void uavStrategy_writesManifestOnSucceeded() throws Exception {
        Path strategy = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/algorithm/facade/UavAlgorithmStrategy.java");
        assertTrue(Files.isRegularFile(strategy), "missing " + strategy);
        String src = read(strategy);
        assertTrue(src.contains("BusiUavSuccessAssembler"),
                "succeeded 须使用 BusiUavSuccessAssembler");
        assertTrue(src.contains("setArtifactManifest") || src.contains("artifactManifest"),
                "须回写 artifactManifest");
    }

    @Test
    void satelliteStrategy_writesManifestOnSucceeded() throws Exception {
        Path strategy = locateModuleRoot().resolve(
                "src/main/java/com/smartrice/gis/algorithm/facade/SatelliteAlgorithmStrategy.java");
        assertTrue(Files.isRegularFile(strategy), "missing " + strategy);
        String src = read(strategy);
        assertTrue(src.contains("BusiSatelliteSuccessAssembler"),
                "succeeded 须使用 BusiSatelliteSuccessAssembler");
        assertTrue(src.contains("setArtifactManifest") || src.contains("artifactManifest"),
                "须回写 artifactManifest");
    }
}
