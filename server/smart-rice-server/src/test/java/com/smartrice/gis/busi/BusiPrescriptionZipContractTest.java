package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.busi.impl.BusiPrescriptionArtifactServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.lang.reflect.Field;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class BusiPrescriptionZipContractTest {

    private BusiPrescriptionArtifactServiceImpl service;
    private BusiPrescriptionTaskMapper taskMapper;
    private RustFsObjectService objectService;

    @BeforeEach
    void setUp() throws Exception {
        service = new BusiPrescriptionArtifactServiceImpl();
        taskMapper = mock(BusiPrescriptionTaskMapper.class);
        objectService = mock(RustFsObjectService.class);
        FarmScopeService farmScopeService = mock(FarmScopeService.class);
        setField("taskMapper", taskMapper);
        setField("rustFsObjectService", objectService);
        setField("objectMapper", new ObjectMapper());
        setField("farmScopeService", farmScopeService);
    }

    @Test
    void readyZipMustExistAndHavePositiveMetadataBeforeStreaming() {
        BusiPrescriptionTask task = readyTask(41L);
        when(taskMapper.selectById(41L)).thenReturn(task);
        when(objectService.exists("prescription/41/dji.zip"))
                .thenReturn(CompletableFuture.completedFuture(true));
        ByteArrayInputStream input = new ByteArrayInputStream(new byte[]{'P', 'K'});
        when(objectService.download("prescription/41/dji.zip"))
                .thenReturn(CompletableFuture.completedFuture(input));

        assertSame(input, service.downloadZip(41L));
    }

    @Test
    void missingReadyObjectFailsClosedAndIsNeverStreamed() {
        when(taskMapper.selectById(42L)).thenReturn(readyTask(42L));
        when(objectService.exists("prescription/42/dji.zip"))
                .thenReturn(CompletableFuture.completedFuture(false));

        BusinessException error = assertThrows(BusinessException.class, () -> service.downloadZip(42L));

        assertEquals(410, error.getCode());
        verify(objectService, never()).download("prescription/42/dji.zip");
    }

    @Test
    void unavailableStorageReturnsExplicitServiceUnavailable() {
        when(taskMapper.selectById(43L)).thenReturn(readyTask(43L));
        when(objectService.exists("prescription/43/dji.zip"))
                .thenReturn(CompletableFuture.failedFuture(new IllegalStateException("local storage offline")));

        BusinessException error = assertThrows(BusinessException.class, () -> service.downloadZip(43L));

        assertEquals(503, error.getCode());
    }

    @Test
    void presignUsesTheSameAuthoritativeAvailabilityGate() {
        when(taskMapper.selectById(44L)).thenReturn(readyTask(44L));
        when(objectService.exists("prescription/44/dji.zip"))
                .thenReturn(CompletableFuture.completedFuture(true));
        PresignedUrlResult signed = PresignedUrlResult.builder().url("http://127.0.0.1/local").build();
        when(objectService.presignDownload("prescription/44/dji.zip", null)).thenReturn(signed);

        assertNotNull(service.getZipPresignedUrl(44L));
        verify(objectService).presignDownload("prescription/44/dji.zip", null);
    }

    @Test
    void zeroSizeMetadataCannotRemainDownloadableReady() {
        BusiPrescriptionTask task = readyTask(45L);
        task.setZipPackage("{\"zip\":{\"status\":\"ready\",\"objectKey\":\"prescription/45/dji.zip\",\"sizeBytes\":0}}");
        when(taskMapper.selectById(45L)).thenReturn(task);

        BusinessException error = assertThrows(BusinessException.class, () -> service.downloadZip(45L));

        assertEquals(410, error.getCode());
        verify(objectService, never()).exists("prescription/45/dji.zip");
    }

    @Test
    void unrecoverableHistoricalZipIsGoneInsteadOfUpstreamFailure() {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(46L);
        task.setStatus("success");
        task.setFarmId(77L);
        task.setZipPackage("{\"zip\":{\"status\":\"failed\","
                + "\"errorMessage\":\"LOCAL_OBJECT_MISSING_SOURCE_UNAVAILABLE\"}}");
        when(taskMapper.selectById(46L)).thenReturn(task);

        BusinessException error = assertThrows(BusinessException.class, () -> service.downloadZip(46L));

        assertEquals(410, error.getCode());
        verify(objectService, never()).exists(org.mockito.ArgumentMatchers.anyString());
        verify(objectService, never()).download(org.mockito.ArgumentMatchers.anyString());
    }

    private BusiPrescriptionTask readyTask(long id) {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(id);
        task.setStatus("success");
        task.setFarmId(77L);
        task.setZipPackage("{\"zip\":{\"status\":\"ready\",\"objectKey\":\"prescription/" + id
                + "/dji.zip\",\"sizeBytes\":128,\"contentType\":\"application/zip\"}}");
        return task;
    }

    private void setField(String name, Object value) throws Exception {
        Field field = BusiPrescriptionArtifactServiceImpl.class.getDeclaredField(name);
        field.setAccessible(true);
        field.set(service, value);
    }
}
