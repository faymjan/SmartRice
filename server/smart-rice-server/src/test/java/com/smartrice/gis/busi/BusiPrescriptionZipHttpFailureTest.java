package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.service.busi.BusiPrescriptionArtifactService;
import com.smartrice.gis.web.business.busi.BusiPrescriptionTaskController;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertFalse;

class BusiPrescriptionZipHttpFailureTest {

    @Test
    void binaryZipEndpointMustNotReturnHttp200ForJsonErrorBody() throws Exception {
        BusiPrescriptionTaskController controller = new BusiPrescriptionTaskController();
        Field field = BusiPrescriptionTaskController.class.getDeclaredField("busiPrescriptionArtifactService");
        field.setAccessible(true);
        field.set(controller, new ZipFailureArtifactService());

        ResponseEntity<?> response = controller.downloadZip(99L);

        assertEquals(410, response.getStatusCode().value());
        assertEquals(MediaType.APPLICATION_JSON, response.getHeaders().getContentType());
        Map<?, ?> body = assertInstanceOf(Map.class, response.getBody());
        assertEquals(410, body.get("code"));
    }

    @Test
    void presignEndpointMustUseTheSameHttpFailureSemantics() throws Exception {
        BusiPrescriptionTaskController controller = new BusiPrescriptionTaskController();
        Field field = BusiPrescriptionTaskController.class.getDeclaredField("busiPrescriptionArtifactService");
        field.setAccessible(true);
        field.set(controller, new ZipFailureArtifactService());

        ResponseEntity<?> response = controller.downloadZipUrl(99L);

        assertEquals(410, response.getStatusCode().value());
        assertEquals(MediaType.APPLICATION_JSON, response.getHeaders().getContentType());
    }

    @Test
    void internalStorageDetailsAreRedactedFromBinaryEndpoint() throws Exception {
        BusiPrescriptionTaskController controller = new BusiPrescriptionTaskController();
        Field field = BusiPrescriptionTaskController.class.getDeclaredField("busiPrescriptionArtifactService");
        field.setAccessible(true);
        field.set(controller, new InternalFailureArtifactService());

        ResponseEntity<?> response = controller.downloadZip(99L);

        assertEquals(500, response.getStatusCode().value());
        Map<?, ?> body = assertInstanceOf(Map.class, response.getBody());
        assertEquals("服务器内部错误", body.get("msg"));
        assertFalse(body.toString().contains("credential"));
    }

    private static class ZipFailureArtifactService implements BusiPrescriptionArtifactService {
        @Override public Map<String, Object> getInputPreview(Long taskId) { return Map.of(); }
        @Override public Path requireInputFile(Long taskId) { return null; }
        @Override public Path requireInputCogPath(Long taskId) { return null; }
        @Override public byte[] downloadTif(Long taskId) { return new byte[0]; }
        @Override public java.io.InputStream downloadZip(Long taskId) {
            throw new BusinessException(410, "ZIP 对象已不可用，请重新生成");
        }
        @Override public byte[] downloadOverlay(Long taskId) { return new byte[0]; }
        @Override public byte[] downloadPdf(Long taskId) { return new byte[0]; }
        @Override public byte[] downloadArtifact(Long taskId, String artifactName) { return new byte[0]; }
        @Override public com.smartrice.gis.common.response.PresignedUrlResult getTifPresignedUrl(Long taskId) { return null; }
        @Override public com.smartrice.gis.common.response.PresignedUrlResult getZipPresignedUrl(Long taskId) {
            throw new BusinessException(410, "ZIP 对象已不可用，请重新生成");
        }
        @Override public com.smartrice.gis.common.response.PresignedUrlResult getPreviewPresignedUrl(Long taskId) { return null; }
        @Override public Map<String, Object> renderTilesMeta(Long taskId) { return Map.of(); }
        @Override public byte[] renderTile(Long taskId, int z, int x, int y) { return new byte[0]; }
        @Override public Map<String, Object> regenerateZip(Long taskId) { return Map.of(); }
    }

    private static final class InternalFailureArtifactService extends ZipFailureArtifactService {
        @Override public java.io.InputStream downloadZip(Long taskId) {
            throw new BusinessException(500, "TEST_ACCESS_KEY_abc123");
        }
    }
}
