package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import com.smartrice.gis.service.busi.BusiPrescriptionTaskLocalCleanupHelper;
import com.smartrice.gis.service.prescription.PrescriptionAlgorithmRunCleanupHelper;
import com.smartrice.gis.service.prescription.PrescriptionArtifactStorageHelper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BusiPrescriptionTaskCleanupHelperTest {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void localCleanup_deletesTaskHomeTree(@TempDir Path temp) throws Exception {
        Long taskId = 4242L;
        Path home = BusiPrescriptionArtifactPaths.taskHome(temp.toString(), taskId);
        Path out = home.resolve("output");
        Files.createDirectories(out);
        Files.writeString(out.resolve("x.tif"), "demo");

        var summary = BusiPrescriptionTaskLocalCleanupHelper.deleteTaskHome(temp.toString(), taskId);
        assertTrue(summary.failedPaths.isEmpty());
        assertFalse(Files.exists(home));
        assertFalse(summary.deletedPaths.isEmpty());
    }

    @Test
    void localCleanup_rejectsPathEscape(@TempDir Path temp) {
        var summary = BusiPrescriptionTaskLocalCleanupHelper.deleteTaskHome(temp.toString(), null);
        assertEquals("invalid_args", summary.skipped);
    }

    @Test
    void isUnderRoot_caseInsensitiveDrive() {
        Path root = Path.of("F:/data/prescription-upload").toAbsolutePath().normalize();
        Path home = root.resolve("123");
        assertTrue(BusiPrescriptionTaskLocalCleanupHelper.isUnderRoot(root, home));
    }

    @Test
    void artifactKeys_collectFromZipAndArchive() {
        String zip = "{\"zip\":{\"status\":\"ready\",\"objectKey\":\"prescription/9/dji.zip\"}}";
        String archive = "{\"items\":[{\"objectKey\":\"prescription/9/input/image.tif\"}]}";
        List<String> keys = PrescriptionArtifactStorageHelper.collectObjectKeysFromJsonBlobs(
                objectMapper, 9L, zip, archive);
        assertTrue(keys.contains("prescription/9/dji.zip"));
        assertTrue(keys.contains("prescription/9/input/image.tif"));
        assertTrue(keys.contains(PrescriptionArtifactStorageHelper.djiZipKey(9L)));
    }

    @Test
    void runIdCandidates_preferAlgorithmRunId() {
        List<String> ids = PrescriptionAlgorithmRunCleanupHelper.resolveRunIdCandidates(
                "2090400000000000099",
                "uuid-not-run",
                "{\"runId\":\"2090400000000000001\"}",
                null,
                objectMapper);
        assertEquals("2090400000000000099", ids.get(0));
        assertTrue(ids.contains("2090400000000000001"));
    }
}
