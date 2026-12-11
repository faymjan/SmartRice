package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.impl.CogTransferTaskServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class CogTransferTaskRecoveryTest {
    @TempDir Path temp;
    final ObjectMapper json = new ObjectMapper();
    final BusiPrescriptionTaskMapper mapper = mock(BusiPrescriptionTaskMapper.class);
    final PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
    final BusiPrescriptionTask task = new BusiPrescriptionTask();
    CogTransferTaskServiceImpl service;

    @BeforeEach void setup() {
        task.setId(91L);
        config.setUploadTempDir(temp.toString());
        config.setCogRunningTimeoutMs(30_000);
        config.setCogStatusTimeoutMs(1_000);
        config.setCogRecoveryMaxAttempts(1);
        service = new CogTransferTaskServiceImpl();
        ReflectionTestUtils.setField(service, "busiPrescriptionTaskMapper", mapper);
        ReflectionTestUtils.setField(service, "prescriptionAlgorithmConfig", config);
        ReflectionTestUtils.setField(service, "objectMapper", json);
        when(mapper.updateCogIfCurrent(anyLong(), nullable(String.class),
                nullable(String.class), anyString())).thenReturn(1);
    }

    @Test void missingCogIdentityFailsClosedInsteadOfRemainingRunning() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "createTime", System.currentTimeMillis())));
        setClient(request -> Mono.error(new AssertionError("network must not be called")));

        syncOne();

        var state = json.readTree(task.getCogTransfer());
        assertEquals("failed", state.path("status").asText());
        assertEquals("COG_TASK_IDENTITY_MISSING", state.path("errorClass").asText());
    }

    @Test void staleCogTaskFailsAtBoundedLedgerDeadline() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "lost", "createTime", 1L)));
        setClient(request -> Mono.error(new AssertionError("network must not be called")));

        syncOne();

        var state = json.readTree(task.getCogTransfer());
        assertEquals("failed", state.path("status").asText());
        assertEquals("COG_TASK_TIMEOUT", state.path("errorClass").asText());
    }

    @Test void adapterRestart404ResubmitsFromRealSourceOnce() throws Exception {
        Path source = temp.resolve("91").resolve("image.tif");
        Files.createDirectories(source.getParent());
        Files.writeString(source, "real-source-fixture");
        Map<String,Object> state = new LinkedHashMap<>();
        state.put("status", "running");
        state.put("cogTaskId", "lost-task");
        state.put("sourcePath", source.toString());
        state.put("cogPath", temp.resolve("91").resolve("input_cog.tif").toString());
        state.put("createTime", System.currentTimeMillis());
        task.setCogTransfer(json.writeValueAsString(state));
        setClient(request -> request.method().name().equals("GET")
                ? Mono.just(ClientResponse.create(HttpStatus.NOT_FOUND).build())
                : Mono.just(ClientResponse.create(HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("{\"data\":{\"cog_task_id\":\"recovered-task\"}}")
                    .build()));

        syncOne();

        var recovered = json.readTree(task.getCogTransfer());
        assertEquals("pending", recovered.path("status").asText());
        assertEquals("recovered-task", recovered.path("cogTaskId").asText());
        assertEquals("lost-task", recovered.path("recoveredFromTaskId").asText());
        assertEquals(1, recovered.path("recoveryAttempts").asInt());
        assertNotEquals(temp.resolve("91").resolve("input_cog.tif").toString(),
                recovered.path("cogPath").asText());
        verify(mapper).updateCogIfCurrent(eq(91L), eq("lost-task"), isNull(), anyString());
        assertEquals(1, recovered.path("attemptHistory").size());
    }

    @Test void secondMissingTaskAfterRecoveryFailsAsOrphan() throws Exception {
        Map<String,Object> state = new LinkedHashMap<>();
        state.put("status", "running");
        state.put("cogTaskId", "lost-again");
        state.put("createTime", System.currentTimeMillis());
        state.put("recoveryAttempts", 1);
        task.setCogTransfer(json.writeValueAsString(state));
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.NOT_FOUND).build()));

        syncOne();

        var failed = json.readTree(task.getCogTransfer());
        assertEquals("failed", failed.path("status").asText());
        assertEquals("COG_ORPHAN_TASK", failed.path("errorClass").asText());
    }

    @Test void successWithoutArtifactCannotClaimSuccess() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "task-1", "createTime", System.currentTimeMillis())));
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.OK)
                .header("Content-Type", "application/json")
                .body("{\"data\":{\"status\":\"success\",\"result\":{\"cog_path\":\""
                        + temp.resolve("missing.tif").toString().replace("\\", "\\\\") + "\"}}}")
                .build()));

        syncOne();

        var failed = json.readTree(task.getCogTransfer());
        assertEquals("failed", failed.path("status").asText());
        assertEquals("COG_ARTIFACT_MISSING", failed.path("errorClass").asText());
    }

    @Test void nonRetryableStatusHttpErrorFailsImmediately() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "task-400", "createTime", System.currentTimeMillis())));
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.BAD_REQUEST).build()));

        syncOne();

        var failed = json.readTree(task.getCogTransfer());
        assertEquals("failed", failed.path("status").asText());
        assertEquals("COG_STATUS_HTTP_ERROR", failed.path("errorClass").asText());
    }

    @Test void adapterRasterFailureClassIsPreservedInJavaLedger() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "task-corrupt", "createTime", System.currentTimeMillis())));
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.OK)
                .header("Content-Type", "application/json")
                .body("{\"data\":{\"status\":\"failed\",\"error_class\":\"RASTER_READ_FAILED\","
                        + "\"error\":\"TIFF pixel block is unreadable\"}}")
                .build()));

        syncOne();

        var failed = json.readTree(task.getCogTransfer());
        assertEquals("failed", failed.path("status").asText());
        assertEquals("RASTER_READ_FAILED", failed.path("errorClass").asText());
        assertEquals("COG 转换失败", failed.path("errorMessage").asText());
    }

    @Test void transientStatusHttpErrorRemainsRetryableUntilLedgerDeadline() throws Exception {
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "task-503", "createTime", System.currentTimeMillis())));
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE).build()));

        syncOne();

        var pending = json.readTree(task.getCogTransfer());
        assertEquals("running", pending.path("status").asText());
        assertEquals("ServiceUnavailable", pending.path("lastSyncError").asText());
    }

    @Test void lateOldCogSuccessCannotOverwriteNewAttemptLedger() throws Exception {
        Path oldOutput = temp.resolve("old-output.tif");
        Files.writeString(oldOutput, "old-artifact");
        task.setCogTransfer(json.writeValueAsString(Map.of(
                "status", "running", "cogTaskId", "old-task", "createTime", System.currentTimeMillis())));
        when(mapper.updateCogIfCurrent(eq(91L), eq("old-task"), isNull(), anyString())).thenReturn(0);
        setClient(request -> Mono.just(ClientResponse.create(HttpStatus.OK)
                .header("Content-Type", "application/json")
                .body("{\"data\":{\"status\":\"success\",\"result\":{\"cog_path\":\""
                        + oldOutput.toString().replace("\\", "\\\\") + "\"}}}")
                .build()));

        syncOne();

        var ledger = json.readTree(task.getCogTransfer());
        assertEquals("running", ledger.path("status").asText());
        assertEquals("old-task", ledger.path("cogTaskId").asText());
        verify(mapper).updateCogIfCurrent(eq(91L), eq("old-task"), isNull(), anyString());
    }

    private void setClient(org.springframework.web.reactive.function.client.ExchangeFunction exchange) {
        ReflectionTestUtils.setField(service, "prescriptionRgbWebClient",
                WebClient.builder().baseUrl("http://unit.invalid").exchangeFunction(exchange).build());
    }

    private void syncOne() {
        ReflectionTestUtils.invokeMethod(service, "syncOne", task);
    }
}
