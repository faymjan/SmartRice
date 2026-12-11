package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.exception.GlobalExceptionHandler;
import com.smartrice.gis.web.business.LocalPaddyJpgController;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.test.util.ReflectionTestUtils;
import software.amazon.awssdk.core.ResponseBytes;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class LocalPaddyJpgServiceTest {
    @TempDir Path root;
    private final S3Client s3 = mock(S3Client.class);
    private final ObjectMapper json = new ObjectMapper();
    private final byte[] bytes = new byte[] {(byte)0xff, (byte)0xd8, 3, 4, (byte)0xff, (byte)0xd9};

    private LocalPaddyJpgService.Asset asset() throws Exception {
        String hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        return new LocalPaddyJpgService.Asset("paddy-condition/preview/2024/yield/" + hash + ".jpg", bytes.length, hash);
    }
    private LocalPaddyJpgService service(LocalPaddyJpgService.Asset asset) {
        var service = new LocalPaddyJpgService(s3, json, "smart-rice-images", "http://127.0.0.1:19000", root.toString());
        ReflectionTestUtils.setField(service, "assets", Map.of(asset.key(), asset));
        return service;
    }
    private void source(LocalPaddyJpgService.Asset asset, byte[] content) throws Exception {
        Path file = root.resolve(asset.key()); Files.createDirectories(file.getParent()); Files.write(file, content);
    }
    private ResponseBytes<GetObjectResponse> response(byte[] content) {
        return ResponseBytes.fromByteArray(GetObjectResponse.builder().contentType("image/jpeg").build(), content);
    }
    @Test void deliveryAndBootstrapAreAbsentUnlessExplicitlyEnabled() {
        new ApplicationContextRunner().withUserConfiguration(LocalPaddyJpgService.class, LocalPaddyJpgController.class)
                .run(context -> { assertEquals(0, context.getBeansOfType(LocalPaddyJpgService.class).size());
                    assertEquals(0, context.getBeansOfType(LocalPaddyJpgController.class).size()); });
    }
    @Test void refusesRemoteObjectStoreBeforeAnyWrite() {
        var service = new LocalPaddyJpgService(s3, json, "smart-rice-assets", "https://production.invalid", "");
        assertThrows(IllegalStateException.class, service::initialize); verifyNoInteractions(s3);
    }
    @Test void validatesAllThirtyTwoManifestKeysAndRejectsTraversal() throws Exception {
        try (var input = getClass().getResourceAsStream("/paddy-condition/preview-manifest.json")) {
            var manifest = json.readTree(input);
            assertEquals(32, LocalPaddyJpgService.parseManifest(manifest).size());
            ((com.fasterxml.jackson.databind.node.ObjectNode)manifest.path("assets").get(0)).put("displayObjectKey", "../secret.jpg");
            assertThrows(IllegalStateException.class, () -> LocalPaddyJpgService.parseManifest(manifest));
        }
    }
    @Test void existingVerifiedObjectIsNeverWrittenAndNeedsNoSeed() throws Exception {
        var asset = asset(); var service = service(asset);
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenReturn(response(bytes));
        service.ensureObjects(); assertArrayEquals(bytes, service.get("smart-rice-images", asset.key()));
        verify(s3, never()).putObject(any(PutObjectRequest.class), any(RequestBody.class));
    }
    @Test void missingObjectIsConditionallyCreatedOnceAndReused() throws Exception {
        var asset = asset(); source(asset, bytes); var service = service(asset);
        AtomicReference<byte[]> stored = new AtomicReference<>();
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenAnswer(call -> {
            if (stored.get() == null) throw NoSuchKeyException.builder().statusCode(404).build();
            return response(stored.get());
        });
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class))).thenAnswer(call -> {
            PutObjectRequest request = call.getArgument(0);
            assertEquals("*", request.overrideConfiguration().orElseThrow().headers().get("If-None-Match").get(0));
            assertEquals("smart-rice-images", request.bucket()); assertEquals("image/jpeg", request.contentType());
            stored.set(bytes); return PutObjectResponse.builder().build();
        });
        service.ensureObjects(); service.ensureObjects();
        verify(s3, times(1)).putObject(any(PutObjectRequest.class), any(RequestBody.class));
    }
    @Test void badSourceAndCorruptExistingObjectFailWithoutOverwrite() throws Exception {
        var asset = asset(); var service = service(asset); source(asset, new byte[bytes.length]);
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenThrow(NoSuchKeyException.builder().statusCode(404).build());
        assertThrows(IllegalStateException.class, service::ensureObjects);
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenReturn(response(new byte[bytes.length]));
        assertThrows(IllegalStateException.class, service::ensureObjects);
        verify(s3, never()).putObject(any(PutObjectRequest.class), any(RequestBody.class));
    }
    @Test void forbiddenOrUnavailableStoreIsNotTreatedAsMissing() throws Exception {
        var service = service(asset());
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenThrow(S3Exception.builder().statusCode(403).build());
        assertThrows(IllegalStateException.class, service::ensureObjects);
        verify(s3, never()).putObject(any(PutObjectRequest.class), any(RequestBody.class));
    }
    @Test void arbitraryKeysAndWrongBucketNeverReachSdk() throws Exception {
        var asset = asset(); var service = service(asset);
        var wrongBucket = assertThrows(BusinessException.class, () -> service.get("smart-rice-assets", asset.key()));
        var wrongKey = assertThrows(BusinessException.class, () -> service.get("smart-rice-images", "other-module/private.jpg"));
        assertEquals(404, new GlobalExceptionHandler().handleBusinessException(wrongBucket).getStatusCode().value());
        assertEquals(404, new GlobalExceptionHandler().handleBusinessException(wrongKey).getStatusCode().value());
        verifyNoInteractions(s3);
    }
    @Test void unavailableObjectReturns503ThroughExistingExceptionContract() throws Exception {
        var asset = asset(); var service = service(asset);
        when(s3.getObjectAsBytes(any(GetObjectRequest.class))).thenThrow(S3Exception.builder().statusCode(403).build());
        var unavailable = assertThrows(BusinessException.class, () -> service.get("smart-rice-images", asset.key()));
        assertEquals(503, new GlobalExceptionHandler().handleBusinessException(unavailable).getStatusCode().value());
    }
    @Test void concurrentCreateIsVerifiedWithoutOverwriting() throws Exception {
        var asset = asset(); source(asset, bytes); var service = service(asset);
        when(s3.getObjectAsBytes(any(GetObjectRequest.class)))
                .thenThrow(NoSuchKeyException.builder().statusCode(404).build()).thenReturn(response(bytes));
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenThrow(S3Exception.builder().statusCode(412).build());
        service.ensureObjects();
        verify(s3, times(1)).putObject(any(PutObjectRequest.class), any(RequestBody.class));
    }
}
