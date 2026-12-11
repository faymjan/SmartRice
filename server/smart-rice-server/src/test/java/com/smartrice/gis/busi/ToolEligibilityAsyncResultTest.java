package com.smartrice.gis.busi;

import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFieldMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskField;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.impl.ToolEligibilityServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertThrows;
import com.smartrice.gis.exception.BusinessException;

class ToolEligibilityAsyncResultTest {

    private static final long TASK_ID = 2096988135909449730L;
    private static final long FARM_ID = 2100812920000000001L;
    private static final long FIELD_ID = 1L;

    private FarmScopeService farmScopeService;
    private SpatialServiceAreaService spatialServiceAreaService;
    private BusiPrescriptionTaskFieldMapper fieldMapper;
    private BusiPrescriptionTaskFileMapper fileMapper;
    private ToolEligibilityServiceImpl service;
    private BusiPrescriptionTask task;

    @BeforeEach
    void setUp() {
        farmScopeService = mock(FarmScopeService.class);
        spatialServiceAreaService = mock(SpatialServiceAreaService.class);
        fieldMapper = mock(BusiPrescriptionTaskFieldMapper.class);
        fileMapper = mock(BusiPrescriptionTaskFileMapper.class);
        service = new ToolEligibilityServiceImpl();
        ReflectionTestUtils.setField(service, "authorization", farmScopeService);
        ReflectionTestUtils.setField(service, "serviceArea", spatialServiceAreaService);
        ReflectionTestUtils.setField(service, "taskFieldMapper", fieldMapper);
        ReflectionTestUtils.setField(service, "taskFileMapper", fileMapper);

        SpatialServiceAreaVO area = new SpatialServiceAreaVO();
        area.setAreaCode("SHANGHAI_CHONGMING");
        area.setBoundaryHash("service-area-hash");
        when(spatialServiceAreaService.requireAuthoritativeArea()).thenReturn(area);
        SpatialScopeResultVO within = new SpatialScopeResultVO("WITHIN", true, false, null, null);
        when(spatialServiceAreaService.classify(any(), org.mockito.ArgumentMatchers.eq(false))).thenReturn(within);
        when(fieldMapper.selectList(any())).thenReturn(List.of(new BusiPrescriptionTaskField()));
        when(fileMapper.selectList(any())).thenReturn(List.of(scopedImage()));
        when(fileMapper.countImagesNotIntersectingTaskAoi(TASK_ID)).thenReturn(0L);
        when(fileMapper.countImagesWithoutSelectedFieldIntersection(TASK_ID, FARM_ID)).thenReturn(0L);

        task = new BusiPrescriptionTask();
        task.setId(TASK_ID);
        task.setFarmId(FARM_ID);
        task.setAlgorithmMode("uav_multispectral");
        task.setServiceAreaCode("SHANGHAI_CHONGMING");
        task.setServiceAreaHash("service-area-hash");
        task.setAoiGeojson("{\"type\":\"Polygon\",\"coordinates\":[]}");
    }

    @Test
    void asyncResultRevalidationUsesPersistedFarmScopeWithoutHttpUserContext() {
        BusiPrescriptionTaskField field = new BusiPrescriptionTaskField();
        field.setFieldId(FIELD_ID);
        when(fieldMapper.selectList(any())).thenReturn(List.of(field));

        service.revalidateForResult(task);

        verify(farmScopeService).revalidateTaskScopeForResult(task);
        verify(farmScopeService, never()).requireTaskAccess(TASK_ID, FARM_ID);
        verify(farmScopeService, never()).requireFieldAccess(FARM_ID, FIELD_ID);
        verify(spatialServiceAreaService).requireFieldWithin(FIELD_ID);
    }

    @Test
    void requestSubmissionStillRequiresUserAndFarmAuthorization() {
        BusiPrescriptionTaskField field = new BusiPrescriptionTaskField();
        field.setFieldId(FIELD_ID);
        when(fieldMapper.selectList(any())).thenReturn(List.of(field));

        service.requireTaskEligible(task);

        verify(farmScopeService).requireTaskAccess(TASK_ID, FARM_ID);
        verify(farmScopeService).requireFieldAccess(FARM_ID, FIELD_ID);
        verify(farmScopeService, never()).revalidateTaskScopeForResult(task);
    }

    @Test
    void uavUsesScopedImageFootprintWithoutTaskAoiOrSelectedFields() {
        task.setAoiGeojson(null);
        when(fieldMapper.selectList(any())).thenReturn(List.of());

        assertDoesNotThrow(() -> service.requireTaskEligible(task));

        verify(fileMapper, never()).countImagesNotIntersectingTaskAoi(TASK_ID);
        verify(fileMapper, never()).countImagesWithoutSelectedFieldIntersection(TASK_ID, FARM_ID);
        verify(spatialServiceAreaService, never()).classify(any(), org.mockito.ArgumentMatchers.eq(false));
    }

    @Test
    void uavStillRejectsImageWithoutValidatedRasterFootprint() {
        BusiPrescriptionTaskFile image = scopedImage();
        image.setScopeStatus("UNRESOLVED");
        image.setScopedStoragePath(null);
        when(fileMapper.selectList(any())).thenReturn(List.of(image));

        BusinessException error = assertThrows(BusinessException.class, () -> service.requireTaskEligible(task));

        assertEquals(422, error.getCode());
        assertTrue(error.getMessage().contains("影像尚未通过上海市服务范围校验"));
    }

    private static BusiPrescriptionTaskFile scopedImage() {
        BusiPrescriptionTaskFile file = new BusiPrescriptionTaskFile();
        file.setFileRole("image");
        file.setScopeStatus("WITHIN");
        file.setScopedStoragePath("G:/data/verified-input.tif");
        return file;
    }
}
