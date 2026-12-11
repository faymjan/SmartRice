package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.service.busi.impl.UavSourcePreviewContract;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class UavSourcePreviewContractTest {
    @TempDir Path temp;

    @Test void onlyUavUploadsCanUseSourcePreview() {
        assertTrue(UavSourcePreviewContract.supports("rgb"));
        assertTrue(UavSourcePreviewContract.supports("uav_multispectral"));
        for (String mode : new String[]{"satellite", "cultivation", "phenology", "unknown", ""}) {
            assertFalse(UavSourcePreviewContract.supports(mode), mode);
        }
        assertFalse(UavSourcePreviewContract.supports(null));
    }

    @Test void uncommittedOrSwappedImageFailsClosed() throws Exception {
        Path expected = temp.resolve("42/image.tif");
        Files.createDirectories(expected.getParent());
        Files.writeString(expected, "source");
        assertDoesNotThrow(() -> UavSourcePreviewContract.requireCommittedImage(expected, expected, 6L));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireCommittedImage(expected, expected, 7L));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireCommittedImage(expected, temp.resolve("other.tif"), 6L));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireCommittedImage(expected, expected, null));
        Files.delete(expected);
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireCommittedImage(expected, expected, 6L));
    }

    @Test void cogMustBelongToLatestImageFile() {
        String path = temp.resolve("42/image.tif").toAbsolutePath().normalize().toString();
        Map<String, Object> bound = Map.of("fileRole", "image", "cogPurpose", "INPUT_COG",
                "sourceFileId", 101L, "sourcePath", path);
        assertDoesNotThrow(() -> UavSourcePreviewContract.requireBoundCog(bound, 101L, path));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireBoundCog(bound, 102L, path));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireBoundCog(bound, 101L, temp.resolve("other.tif").toString()));
        assertThrows(BusinessException.class,
                () -> UavSourcePreviewContract.requireBoundCog(Map.of(), 101L, path));
    }
}
