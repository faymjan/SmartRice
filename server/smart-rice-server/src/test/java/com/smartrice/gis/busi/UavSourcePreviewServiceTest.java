package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.service.CogTransferTaskService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.busi.impl.BusiPrescriptionArtifactServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.test.util.ReflectionTestUtils;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class UavSourcePreviewServiceTest {
    @TempDir Path temp;
    BusiPrescriptionTaskMapper tasks;
    BusiPrescriptionTaskFileMapper files;
    CogTransferTaskService cogs;
    FarmScopeService farms;
    BusiPrescriptionArtifactServiceImpl service;
    BusiPrescriptionTask task;
    BusiPrescriptionTaskFile file;

    @BeforeEach void setUp() {
        tasks = mock(BusiPrescriptionTaskMapper.class);
        files = mock(BusiPrescriptionTaskFileMapper.class);
        cogs = mock(CogTransferTaskService.class);
        farms = mock(FarmScopeService.class);
        service = new BusiPrescriptionArtifactServiceImpl();
        PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
        config.setUploadTempDir(temp.toString());
        ReflectionTestUtils.setField(service, "taskMapper", tasks);
        ReflectionTestUtils.setField(service, "fileMapper", files);
        ReflectionTestUtils.setField(service, "cogTransferTaskService", cogs);
        ReflectionTestUtils.setField(service, "farmScopeService", farms);
        ReflectionTestUtils.setField(service, "prescriptionAlgorithmConfig", config);
        ReflectionTestUtils.setField(service, "objectMapper", new ObjectMapper());
        task = new BusiPrescriptionTask();
        task.setId(42L);
        task.setFarmId(101L);
        file = new BusiPrescriptionTaskFile();
        file.setId(501L);
        file.setTaskId(42L);
        file.setFileRole("image");
        file.setFileSize(6L);
        file.setOriginalName("image.tif");
        when(tasks.selectById(42L)).thenReturn(task);
        when(files.selectOne(any())).thenReturn(file);
        when(cogs.previewInfo(42L)).thenReturn(Map.of("cogStatus", "success", "cogUrl", "/old/cog"));
    }

    private Path image(Path path) throws Exception {
        Files.createDirectories(path.getParent());
        Files.writeString(path, "source");
        file.setStoragePath(path.toString());
        when(cogs.requireReadyCogFile(42L)).thenReturn(path);
        return path;
    }

    @Test void legacyRgbPreviewKeepsItsHistoricalSourcePath() throws Exception {
        task.setAlgorithmMode("rgb");
        Path legacy = image(temp.resolve("legacy-rgb/image.tif"));
        Map<String, Object> preview = service.getInputPreview(42L);
        assertEquals("success", preview.get("cogStatus"));
        assertEquals("/business/busi/prescription-task/42/input/cog", preview.get("cogUrl"));
        assertEquals(legacy, service.requireInputFile(42L));
        assertEquals(legacy, service.requireInputCogPath(42L));
        verify(farms, atLeastOnce()).requireTaskAccess(42L, 101L);
    }

    @Test void multispectralPreviewRequiresCommittedImageAndBoundReadyCog() throws Exception {
        task.setAlgorithmMode("uav_multispectral");
        Path source = image(temp.resolve("42/image.tif"));
        task.setCogTransfer(new ObjectMapper().writeValueAsString(Map.of(
                "fileRole", "image", "cogPurpose", "INPUT_COG",
                "sourceFileId", 501L, "sourcePath", source.toString())));
        assertEquals("success", service.getInputPreview(42L).get("cogStatus"));
        assertEquals(source, service.requireInputCogPath(42L));
        when(cogs.previewInfo(42L)).thenReturn(Map.of("cogStatus", "running"));
        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.getInputPreview(42L)).getCode());
    }

    @Test void unauthorizedTaskIsRejectedBeforeFileOrCogLookup() {
        task.setAlgorithmMode("uav_multispectral");
        doThrow(new BusinessException(404, "处方任务不存在"))
                .when(farms).requireTaskAccess(42L, 101L);
        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.getInputPreview(42L)).getCode());
        verify(files, never()).selectOne(any());
        verifyNoInteractions(cogs);
    }

    @Test void nonUavModeAndMissingImageFailClosed() {
        for (String mode : new String[]{"satellite", "cultivation", "phenology", "unknown"}) {
            task.setAlgorithmMode(mode);
            assertEquals(400, assertThrows(BusinessException.class,
                    () -> service.getInputPreview(42L)).getCode(), mode);
        }
        task.setAlgorithmMode("uav_multispectral");
        when(files.selectOne(any())).thenReturn(null);
        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.getInputPreview(42L)).getCode());
    }

    @Test void incompleteUploadAndStaleCogFailClosed() throws Exception {
        task.setAlgorithmMode("uav_multispectral");
        Path source = image(temp.resolve("42/image.tif"));
        file.setFileSize(7L);
        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.getInputPreview(42L)).getCode());
        file.setFileSize(6L);
        task.setCogTransfer(new ObjectMapper().writeValueAsString(Map.of(
                "fileRole", "image", "cogPurpose", "INPUT_COG",
                "sourceFileId", 999L, "sourcePath", source.toString())));
        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.getInputPreview(42L)).getCode());
    }
}
