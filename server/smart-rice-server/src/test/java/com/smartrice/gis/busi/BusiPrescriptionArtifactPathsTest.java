package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactPaths;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class BusiPrescriptionArtifactPathsTest {

    @TempDir
    Path temp;

    @Test
    void taskHome_and_outputDir_resolveUnderUploadRoot() {
        Path home = BusiPrescriptionArtifactPaths.taskHome(temp.toString(), 1001L);
        assertEquals(temp.resolve("1001").toAbsolutePath().normalize(), home);
        assertEquals(home.resolve("output"), BusiPrescriptionArtifactPaths.outputDir(temp.toString(), 1001L));
    }

    @Test
    void mergedImagePath_and_inputBandPath_resolveUnderTaskHome() {
        Path merged = BusiPrescriptionArtifactPaths.mergedImagePath(temp.toString(), 2002L);
        assertEquals(temp.resolve("2002").resolve("image.tif").toAbsolutePath().normalize(), merged);
        Path bandR = BusiPrescriptionArtifactPaths.inputBandPath(temp.toString(), 2002L, "image_r");
        assertEquals(temp.resolve("2002").resolve("input").resolve("image_r.tif").toAbsolutePath().normalize(), bandR);
        Path inputDir = BusiPrescriptionArtifactPaths.inputDir(temp.toString(), 2002L);
        assertEquals(temp.resolve("2002").resolve("input").toAbsolutePath().normalize(), inputDir);
    }

    @Test
    void sanitizeArtifactName_rejectsTraversalAndUnknown() {
        assertEquals("analysis_report_rgb.pdf",
                BusiPrescriptionArtifactPaths.sanitizeArtifactName("analysis_report_rgb.pdf"));
        assertThrows(BusinessException.class,
                () -> BusiPrescriptionArtifactPaths.sanitizeArtifactName("output/analysis_report_rgb.pdf"));
        assertThrows(BusinessException.class,
                () -> BusiPrescriptionArtifactPaths.sanitizeArtifactName("output\\analysis_report_rgb.pdf"));
        for (String malicious : new String[]{
                "../secret.txt", "..\\secret.txt", "C:\\secret.txt", "C:/secret.txt",
                "\\\\server\\share\\secret.txt", "/etc/passwd", "%2e%2e%2fsecret.txt",
                "%252e%252e%252fsecret.txt", "..\\/secret.txt", "analysis_report_rgb.pdf\u0000.png",
                "analysis_report_rgb.pdf\u0001"
        }) {
            assertThrows(BusinessException.class,
                    () -> BusiPrescriptionArtifactPaths.sanitizeArtifactName(malicious), malicious);
        }
        assertThrows(BusinessException.class,
                () -> BusiPrescriptionArtifactPaths.sanitizeArtifactName("analysis_report_rgb.pdf\r\nX-Evil: 1"));
        assertThrows(BusinessException.class,
                () -> BusiPrescriptionArtifactPaths.sanitizeArtifactName("evil.exe"));
    }

    @Test
    void requireExistingFile_404WhenMissing() throws Exception {
        Path file = temp.resolve("a.tif");
        assertThrows(BusinessException.class,
                () -> BusiPrescriptionArtifactPaths.requireExistingFile(file, "处方 GeoTIFF"));
        Files.writeString(file, "x");
        assertEquals(file, BusiPrescriptionArtifactPaths.requireExistingFile(file, "处方 GeoTIFF"));
    }

    @Test
    void resolvePreviewOrOverlay_prefersPreview() throws Exception {
        Path out = BusiPrescriptionArtifactPaths.outputDir(temp.toString(), 42L);
        Files.createDirectories(out);
        Path preview = out.resolve(BusiPrescriptionArtifactPaths.DEFAULT_PREVIEW);
        Path overlay = out.resolve(BusiPrescriptionArtifactPaths.FALLBACK_OVERLAY);
        Files.writeString(overlay, "o");
        assertEquals(overlay, BusiPrescriptionArtifactPaths.resolvePreviewOrOverlay(temp.toString(), 42L));
        Files.writeString(preview, "p");
        assertEquals(preview, BusiPrescriptionArtifactPaths.resolvePreviewOrOverlay(temp.toString(), 42L));
    }
}
