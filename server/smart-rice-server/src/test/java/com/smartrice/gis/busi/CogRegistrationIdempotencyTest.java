package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.service.impl.CogRegistrationService;
import com.smartrice.gis.service.impl.CogRegistrationLedger;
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
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CogRegistrationIdempotencyTest {
    @TempDir Path temp;
    final ObjectMapper json = new ObjectMapper();
    final BusiPrescriptionTaskMapper tasks = mock(BusiPrescriptionTaskMapper.class);
    final BusiPrescriptionTaskFileMapper files = mock(BusiPrescriptionTaskFileMapper.class);
    final BusiPrescriptionTask task = new BusiPrescriptionTask();
    final BusiPrescriptionTaskFile file = new BusiPrescriptionTaskFile();
    final AtomicInteger submits = new AtomicInteger();
    CogRegistrationService registration;

    @BeforeEach void setup() throws Exception {
        Path image = temp.resolve("91").resolve("image.tif");
        Files.createDirectories(image.getParent());
        Files.writeString(image, "committed-image-fixture");
        task.setId(91L);
        task.setCogTransfer("{}");
        file.setId(501L);
        file.setTaskId(91L);
        file.setFileRole("image");
        file.setStoragePath(image.toString());
        file.setFileSize(Files.size(image));
        when(tasks.lockForCogRegistration(91L)).thenReturn(91L);
        when(tasks.selectById(91L)).thenReturn(task);
        when(tasks.updateById(task)).thenReturn(1);
        when(files.selectOne(any())).thenReturn(file);
        PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
        config.setUploadTempDir(temp.toString());
        config.setReadTimeoutMs(1_000);
        registration = newRegistration(config);
    }

    @Test void schedulerCannotRegisterAnImageBeforeCommittedFileRowExists() {
        when(files.selectOne(any())).thenReturn(null);
        assertEquals(CogRegistrationService.Outcome.WAITING_FOR_COMMITTED_IMAGE, registration.ensure(91L));
        assertEquals(0, submits.get());
        verify(tasks, never()).updateById(any(BusiPrescriptionTask.class));
    }

    @Test void schedulerCannotRegisterTruncatedImageWhileOldFileRowStillExists() {
        file.setFileSize(file.getFileSize() + 1);
        assertEquals(CogRegistrationService.Outcome.WAITING_FOR_COMMITTED_IMAGE, registration.ensure(91L));
        assertEquals(0, submits.get());
    }

    @Test void sameSourceRolePurposeHasOneActiveCogAcrossTwoAndFourThreadRaces() throws Exception {
        runRace(2);
        assertEquals(1, submits.get());
        assertEquals("pending", json.readTree(task.getCogTransfer()).path("status").asText());
        assertEquals("image", json.readTree(task.getCogTransfer()).path("fileRole").asText());
        assertEquals("INPUT_COG", json.readTree(task.getCogTransfer()).path("cogPurpose").asText());
        assertEquals(64, json.readTree(task.getCogTransfer()).path("sourceFingerprint").asText().length());
        runRace(4);
        assertEquals(1, submits.get());
    }

    @Test void restartWithPersistedPendingLedgerDoesNotResubmit() {
        assertEquals(CogRegistrationService.Outcome.SUBMITTED, registration.ensure(91L));
        assertEquals(1, submits.get());
        PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
        config.setUploadTempDir(temp.toString());
        CogRegistrationService afterRestart = newRegistration(config);
        assertEquals(CogRegistrationService.Outcome.REUSED, afterRestart.ensure(91L));
        assertEquals(1, submits.get());
    }

    @Test void restartAfterExternalAcceptBeforeConfirmKeepsDurableClaimAndForbidsResubmit() throws Exception {
        PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
        config.setUploadTempDir(temp.toString());
        CogRegistrationLedger claimLedger = newLedger(config);
        var claim = claimLedger.reserve(91L);
        assertEquals(CogRegistrationLedger.Outcome.SUBMITTED, claim.outcome());
        assertEquals("registering", json.readTree(task.getCogTransfer()).path("status").asText());
        assertTrue(json.readTree(task.getCogTransfer()).path("claimId").asText().length() >= 16);
        // The process disappears after Python accepted but before confirm().
        submits.incrementAndGet();
        assertEquals(CogRegistrationService.Outcome.REUSED, newRegistration(config).ensure(91L));
        assertEquals(1, submits.get());
    }

    @Test void unknownAcceptedIdentityExpiresFailClosedOnlyAfterWorkerDeadline() throws Exception {
        PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
        config.setUploadTempDir(temp.toString());
        config.setCogRunningTimeoutMs(1);
        CogRegistrationLedger claimLedger = newLedger(config);
        claimLedger.reserve(91L);
        var state = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(task.getCogTransfer());
        state.put("createTime", System.currentTimeMillis() - 61_000L);
        task.setCogTransfer(json.writeValueAsString(state));
        assertTrue(claimLedger.expireIndeterminate(91L));
        assertEquals("failed", json.readTree(task.getCogTransfer()).path("status").asText());
        assertEquals("COG_SUBMISSION_IDENTITY_UNKNOWN",
                json.readTree(task.getCogTransfer()).path("errorClass").asText());
        assertEquals(0, submits.get());
    }

    @Test void succeededSameSourceIsNotRegisteredAgainByRepeatedComplete() throws Exception {
        registration.ensure(91L);
        var ledger = json.readTree(task.getCogTransfer());
        var state = (com.fasterxml.jackson.databind.node.ObjectNode) ledger;
        state.put("status", "success");
        task.setCogTransfer(json.writeValueAsString(state));
        assertEquals(CogRegistrationService.Outcome.REUSED, registration.ensure(91L));
        assertEquals(1, submits.get());
    }

    @Test void replacedCommittedFileCreatesNewAttemptWithOldIdentityProvenance() throws Exception {
        registration.ensure(91L);
        var state = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(task.getCogTransfer());
        String firstOutput = state.path("cogPath").asText();
        state.put("status", "success");
        task.setCogTransfer(json.writeValueAsString(state));
        file.setId(502L);
        assertEquals(CogRegistrationService.Outcome.SUBMITTED, registration.ensure(91L));
        assertEquals(2, submits.get());
        var ledger = json.readTree(task.getCogTransfer());
        assertNotEquals(firstOutput, ledger.path("cogPath").asText());
        assertEquals(1, ledger.path("attemptHistory").size());
        assertEquals("cog-fixture-1", ledger.path("attemptHistory").get(0).path("cogTaskId").asText());
        assertEquals(firstOutput, ledger.path("attemptHistory").get(0).path("cogPath").asText());
    }

    private CogRegistrationService newRegistration(PrescriptionAlgorithmConfig config) {
        CogRegistrationService service = new CogRegistrationService();
        ReflectionTestUtils.setField(service, "ledger", newLedger(config));
        ReflectionTestUtils.setField(service, "config", config);
        WebClient web = WebClient.builder().baseUrl("http://unit.invalid").exchangeFunction(request -> {
            int number = submits.incrementAndGet();
            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("{\"data\":{\"cog_task_id\":\"cog-fixture-" + number + "\"}}")
                    .build());
        }).build();
        ReflectionTestUtils.setField(service, "cogWebClient", web);
        return service;
    }

    private CogRegistrationLedger newLedger(PrescriptionAlgorithmConfig config) {
        CogRegistrationLedger claimLedger = new CogRegistrationLedger();
        ReflectionTestUtils.setField(claimLedger, "taskMapper", tasks);
        ReflectionTestUtils.setField(claimLedger, "fileMapper", files);
        ReflectionTestUtils.setField(claimLedger, "config", config);
        ReflectionTestUtils.setField(claimLedger, "objectMapper", json);
        return claimLedger;
    }

    private void runRace(int threads) throws Exception {
        var executor = Executors.newFixedThreadPool(threads);
        try {
            CountDownLatch start = new CountDownLatch(1);
            List<java.util.concurrent.Future<CogRegistrationService.Outcome>> futures = new ArrayList<>();
            for (int index = 0; index < threads; index++) {
                futures.add(executor.submit(() -> {
                    start.await(5, TimeUnit.SECONDS);
                    return registration.ensure(91L);
                }));
            }
            start.countDown();
            int submitted = 0;
            for (var future : futures) {
                var outcome = future.get(10, TimeUnit.SECONDS);
                if (outcome == CogRegistrationService.Outcome.SUBMITTED) submitted++;
                else assertEquals(CogRegistrationService.Outcome.REUSED, outcome);
            }
            assertTrue(submitted <= 1);
        }
        finally { executor.shutdownNow(); }
    }
}
