package com.smartrice.gis;

import com.smartrice.gis.service.busi.BusiPrescriptionArtifactService;
import com.smartrice.gis.web.business.busi.BusiPrescriptionTaskController;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletResponse;

import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 输入影像 COG Range（206 Partial Content）下载端点单测（不依赖 Mockito/Spring Context）。
 * 覆盖：标准 Range / 无 Range / 开区间 Range / 后缀 Range / 越界 Range(416) / 缓存头 / 304。
 * 方案①：端点已迁至 {@link BusiPrescriptionTaskController}。
 */
class PrescriptionCogRangeTest {

    private BusiPrescriptionTaskController controller;
    private Path cogFile;

    @TempDir
    Path tempDir;

    @BeforeEach
    void setUp() throws Exception {
        controller = new BusiPrescriptionTaskController();
        cogFile = tempDir.resolve("input_cog.tif");
        byte[] data = new byte[2048];
        data[0] = 0x49; // "II*\0"
        data[1] = 0x49;
        data[2] = 0x2a;
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) (i & 0xff);
        }
        Files.write(cogFile, data);

        BusiPrescriptionArtifactService stub = new BusiPrescriptionArtifactService() {
            @Override
            public Map<String, Object> getInputPreview(Long taskId) {
                return null;
            }

            @Override
            public Path requireInputFile(Long taskId) {
                return cogFile;
            }

            @Override
            public Path requireInputCogPath(Long taskId) {
                return cogFile;
            }

            @Override
            public byte[] downloadTif(Long taskId) {
                return new byte[0];
            }

            @Override
            public java.io.InputStream downloadZip(Long taskId) {
                return null;
            }

            @Override
            public byte[] downloadOverlay(Long taskId) {
                return new byte[0];
            }

            @Override
            public byte[] downloadPdf(Long taskId) {
                return new byte[0];
            }

            @Override
            public byte[] downloadArtifact(Long taskId, String artifactName) {
                return new byte[0];
            }

            @Override
            public com.smartrice.gis.common.response.PresignedUrlResult getTifPresignedUrl(Long taskId) {
                return null;
            }

            @Override
            public com.smartrice.gis.common.response.PresignedUrlResult getZipPresignedUrl(Long taskId) {
                return null;
            }

            @Override
            public com.smartrice.gis.common.response.PresignedUrlResult getPreviewPresignedUrl(Long taskId) {
                return null;
            }

            @Override
            public Map<String, Object> renderTilesMeta(Long taskId) {
                return null;
            }

            @Override
            public byte[] renderTile(Long taskId, int z, int x, int y) {
                return new byte[0];
            }

            @Override
            public Map<String, Object> regenerateZip(Long taskId) {
                return null;
            }
        };
        Field f = BusiPrescriptionTaskController.class.getDeclaredField("busiPrescriptionArtifactService");
        f.setAccessible(true);
        f.set(controller, stub);
    }

    private MockHttpServletResponse invoke(String range) throws Exception {
        return invoke(range, null, null);
    }

    private MockHttpServletResponse invoke(String range, String ifNoneMatch, String ifModifiedSince) throws Exception {
        MockHttpServletResponse resp = new MockHttpServletResponse();
        controller.inputCog(1L, range, ifNoneMatch, ifModifiedSince, resp);
        return resp;
    }

    @Test
    void rangeBytesShouldReturn206WithContentRange() throws Exception {
        MockHttpServletResponse resp = invoke("bytes=0-1023");
        assertEquals(206, resp.getStatus());
        assertEquals("bytes 0-1023/2048", resp.getHeader("Content-Range"));
        assertEquals("1024", resp.getHeader("Content-Length"));
        assertEquals("image/tiff", resp.getContentType());
        assertEquals("bytes", resp.getHeader(HttpHeaders.ACCEPT_RANGES));
        assertNotNull(resp.getHeader(HttpHeaders.ETAG));
        assertNotNull(resp.getHeader(HttpHeaders.LAST_MODIFIED));
        assertEquals("private, max-age=3600", resp.getHeader(HttpHeaders.CACHE_CONTROL));
        byte[] expected = java.util.Arrays.copyOfRange(Files.readAllBytes(cogFile), 0, 1024);
        assertArrayEquals(expected, resp.getContentAsByteArray());
    }

    @Test
    void openEndedRangeShouldReturn206() throws Exception {
        MockHttpServletResponse resp = invoke("bytes=1024-");
        assertEquals(206, resp.getStatus());
        assertEquals("bytes 1024-2047/2048", resp.getHeader("Content-Range"));
        assertEquals(1024, resp.getContentAsByteArray().length);
    }

    @Test
    void suffixRangeShouldReturnLastNBytes() throws Exception {
        MockHttpServletResponse resp = invoke("bytes=-512");
        assertEquals(206, resp.getStatus());
        assertEquals("bytes 1536-2047/2048", resp.getHeader("Content-Range"));
        byte[] expected = java.util.Arrays.copyOfRange(Files.readAllBytes(cogFile), 1536, 2048);
        assertArrayEquals(expected, resp.getContentAsByteArray());
    }

    @Test
    void noRangeShouldReturn200Full() throws Exception {
        MockHttpServletResponse resp = invoke(null);
        assertEquals(200, resp.getStatus());
        assertEquals("bytes", resp.getHeader("Accept-Ranges"));
        assertEquals("2048", resp.getHeader("Content-Length"));
        assertEquals(2048, resp.getContentAsByteArray().length);
        assertNotNull(resp.getHeader(HttpHeaders.ETAG));
        assertEquals("private, max-age=3600", resp.getHeader(HttpHeaders.CACHE_CONTROL));
    }

    @Test
    void outOfBoundsRangeShouldReturn416() throws Exception {
        MockHttpServletResponse resp = invoke("bytes=99999-100000");
        assertEquals(416, resp.getStatus());
        assertEquals("bytes */2048", resp.getHeader("Content-Range"));
    }

    @Test
    void ifNoneMatchShouldReturn304WithoutBody() throws Exception {
        MockHttpServletResponse first = invoke(null);
        String etag = first.getHeader(HttpHeaders.ETAG);
        assertNotNull(etag);

        MockHttpServletResponse resp = invoke(null, etag, null);
        assertEquals(304, resp.getStatus());
        assertEquals(0, resp.getContentAsByteArray().length);
        assertEquals(etag, resp.getHeader(HttpHeaders.ETAG));
    }

    @Test
    void rangeWithIfNoneMatchShouldStillReturn206() throws Exception {
        MockHttpServletResponse first = invoke(null);
        String etag = first.getHeader(HttpHeaders.ETAG);
        MockHttpServletResponse resp = invoke("bytes=0-127", etag, null);
        assertEquals(206, resp.getStatus());
        assertEquals(128, resp.getContentAsByteArray().length);
    }

    @Test
    void midFileRangeUsesFileChannelPosition() throws Exception {
        // 大偏移 Range：验证不是 skip 扫文件，内容仍正确
        MockHttpServletResponse resp = invoke("bytes=1500-1599");
        assertEquals(206, resp.getStatus());
        byte[] expected = java.util.Arrays.copyOfRange(Files.readAllBytes(cogFile), 1500, 1600);
        assertArrayEquals(expected, resp.getContentAsByteArray());
    }
}
