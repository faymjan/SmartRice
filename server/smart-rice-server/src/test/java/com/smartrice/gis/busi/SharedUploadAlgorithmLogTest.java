package com.smartrice.gis.busi;

import com.smartrice.gis.service.impl.PrescriptionChunkUploadServiceImpl;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class SharedUploadAlgorithmLogTest {
    @Test void trueBusiAlgorithmModeLabelsRgbAndM3mIndependently() throws Exception {
        Method label = PrescriptionChunkUploadServiceImpl.class
                .getDeclaredMethod("algorithmLogLabel", String.class);
        label.setAccessible(true);
        assertEquals("RGB", label.invoke(null, "rgb"));
        assertEquals("M3M", label.invoke(null, "uav_multispectral"));
    }

    @Test void sharedUploadLogIncludesActualTaskRoleAndChunkTotalWithoutFalseRgbLiteral() throws Exception {
        Path cwd = Path.of("").toAbsolutePath().normalize();
        Path business = Files.isDirectory(cwd.resolve("smart-rice-business/src/main/java"))
                ? cwd.resolve("smart-rice-business") : cwd.resolve("../smart-rice-business");
        String source = Files.readString(business.resolve(
                "src/main/java/com/smartrice/gis/service/impl/PrescriptionChunkUploadServiceImpl.java"),
                StandardCharsets.UTF_8);
        assertFalse(source.contains("RGB chunk uploaded"));
        assertFalse(source.contains("RGB chunk init"));
        assertTrue(source.contains("operation=CHUNK_UPLOAD algorithmKey={} algorithm={} taskId={} fileRole={} chunk={} chunkTotal={}"));
        assertTrue(source.contains("resolveFileRole(session.getFileRole())"));
        assertTrue(source.contains("task.algorithmMode()"));
        assertTrue(source.contains("TransactionSynchronizationManager.registerSynchronization"));
        assertTrue(source.contains("afterCommit() { enqueueCommittedCog(taskId); }"));
    }
}
