package com.smartrice.gis.busi;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFieldMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskCreateBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskFileBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskQuery;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;
import com.smartrice.gis.service.busi.impl.BusiPrescriptionTaskServiceImpl;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.nullable;
import static org.mockito.Mockito.*;
import org.mockito.ArgumentCaptor;

/**
 * P0：BusiPrescriptionTaskService 行为单测（Mock Mapper，不连库）。
 */
class BusiPrescriptionTaskServiceTest {

    private BusiPrescriptionTaskMapper taskMapper;
    private BusiPrescriptionTaskFieldMapper fieldMapper;
    private BusiPrescriptionTaskFileMapper fileMapper;
    private BusiPrescriptionTaskServiceImpl service;
    private final AtomicLong idSeq = new AtomicLong(1000);

    @BeforeEach
    void setUp() throws Exception {
        taskMapper = mock(BusiPrescriptionTaskMapper.class);
        fieldMapper = mock(BusiPrescriptionTaskFieldMapper.class);
        fileMapper = mock(BusiPrescriptionTaskFileMapper.class);
        FarmScopeService farmScopeService = mock(FarmScopeService.class);
        service = new BusiPrescriptionTaskServiceImpl();
        inject(service, "taskMapper", taskMapper);
        inject(service, "fieldMapper", fieldMapper);
        inject(service, "fileMapper", fileMapper);
        inject(service, "farmScopeService", farmScopeService);
        SpatialServiceAreaService spatialServiceAreaService = mock(SpatialServiceAreaService.class);
        SpatialServiceAreaVO area = new SpatialServiceAreaVO();
        area.setAreaCode("SHANGHAI"); area.setBoundaryVersion(1L); area.setBoundaryHash("shanghai-hash");
        when(spatialServiceAreaService.requireAuthoritativeArea()).thenReturn(area);
        when(spatialServiceAreaService.requireWithinOrExplicitClip(nullable(String.class), anyBoolean()))
                .thenAnswer(inv -> inv.getArgument(0));
        inject(service, "spatialServiceAreaService", spatialServiceAreaService);
        when(farmScopeService.requireAuthorizedFarm(anyLong())).thenReturn(new com.smartrice.gis.models.vo.FarmVO());
        when(farmScopeService.boundaryVersion(77L)).thenReturn(1L);
        when(farmScopeService.boundaryHash(77L)).thenReturn("test-scope-hash");
        when(farmScopeService.currentUserId()).thenReturn(88L);
        when(farmScopeService.requireWithinOrExplicitClip(eq(77L), nullable(String.class), anyBoolean()))
                .thenAnswer(inv -> inv.getArgument(1));
        inject(service, "objectMapper", new ObjectMapper());
        com.smartrice.gis.config.PrescriptionAlgorithmConfig cfg =
                new com.smartrice.gis.config.PrescriptionAlgorithmConfig();
        cfg.setUploadTempDir("./data/prescription-upload-test");
        inject(service, "prescriptionAlgorithmConfig", cfg);
        com.smartrice.gis.service.busi.BusiTaskCleanupJobService jobService =
                mock(com.smartrice.gis.service.busi.BusiTaskCleanupJobService.class);
        when(jobService.enqueueFromTask(any(), any())).thenReturn(9001L);
        inject(service, "busiTaskCleanupJobService", jobService);

        when(taskMapper.insert(any(BusiPrescriptionTask.class))).thenAnswer(inv -> {
            BusiPrescriptionTask t = inv.getArgument(0);
            t.setId(idSeq.incrementAndGet());
            return 1;
        });
        when(fieldMapper.insert(any(com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskField.class))).thenReturn(1);
        when(fileMapper.insert(any(BusiPrescriptionTaskFile.class))).thenAnswer(inv -> {
            BusiPrescriptionTaskFile f = inv.getArgument(0);
            f.setId(idSeq.incrementAndGet());
            return 1;
        });
        when(fieldMapper.delete(any())).thenReturn(1);
        when(fileMapper.delete(any())).thenReturn(1);
    }

    @Test
    void create_rejectsInvalidMode() {
        BusiPrescriptionTaskCreateBO bo = new BusiPrescriptionTaskCreateBO();
        bo.setTaskName("t1");
        bo.setAlgorithmMode("bad");
        assertThrows(IllegalArgumentException.class, () -> service.create(bo));
    }

    @Test
    void rgbMultispectralAndSatelliteCreateWithoutFarmContext() {
        for (String mode : List.of("rgb", "uav_multispectral", "satellite")) {
            BusiPrescriptionTaskCreateBO bo = new BusiPrescriptionTaskCreateBO();
            bo.setTaskName("Shanghai " + mode);
            bo.setAlgorithmMode(mode);
            bo.setFarmId(null);
            assertNotNull(service.create(bo));
        }

        ArgumentCaptor<BusiPrescriptionTask> created = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper, times(3)).insert(created.capture());
        assertTrue(created.getAllValues().stream().allMatch(task -> task.getFarmId() == null));
        assertTrue(created.getAllValues().stream().allMatch(task -> "SHANGHAI".equals(task.getServiceAreaCode())));
    }

    @Test
    void create_andGet_ok() {
        when(taskMapper.selectById(anyLong())).thenAnswer(inv -> {
            BusiPrescriptionTask t = new BusiPrescriptionTask();
            t.setId(inv.getArgument(0));
            t.setTaskName("demo");
            t.setStatus(BusiTaskStatusEnum.DRAFT.getCode());
            t.setAlgorithmMode("rgb");
            t.setFarmId(77L);
            t.setScopeStatus("VALID");
            return t;
        });
        when(fieldMapper.selectList(any())).thenReturn(List.of());
        when(fileMapper.selectList(any())).thenReturn(List.of());

        BusiPrescriptionTaskCreateBO bo = new BusiPrescriptionTaskCreateBO();
        bo.setTaskName("demo");
        bo.setAlgorithmMode("rgb");
        bo.setFarmId(77L);
        bo.setFieldIds(List.of("11", "22"));
        Long id = service.create(bo);
        assertNotNull(id);
        ArgumentCaptor<BusiPrescriptionTask> created = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).insert(created.capture());
        assertEquals(88L, created.getValue().getOwnerUserId());
        assertEquals("VERIFIED_CURRENT_PRINCIPAL", created.getValue().getOwnerResolutionStatus());
        verify(fieldMapper, times(2)).insert(any(com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskField.class));

        BusiPrescriptionTaskVO vo = service.getById(id);
        assertEquals("demo", vo.getTaskName());
        assertEquals("rgb", vo.getAlgorithmMode());
    }

    @Test
    void delete_running_forbidden() {
        BusiPrescriptionTask t = new BusiPrescriptionTask();
        t.setId(1L);
        t.setStatus(BusiTaskStatusEnum.RUNNING.getCode());
        t.setFarmId(77L);
        when(taskMapper.selectById(1L)).thenReturn(t);
        BusinessException ex = assertThrows(BusinessException.class, () -> service.delete(1L));
        assertEquals(409, ex.getCode());
    }

    @Test
    void getById_exposesScientificInvalidationWithoutRemovingHistory() {
        BusiPrescriptionTask t = new BusiPrescriptionTask();
        t.setId(55L);
        t.setStatus(BusiTaskStatusEnum.SUCCESS.getCode());
        t.setAlgorithmMode("uav_multispectral");
        t.setFarmId(77L);
        t.setResultSummary("{\"scientific_validity\":{\"status\":\"INVALIDATED\","
                + "\"recompute_required\":true,\"algorithm_source_commit\":\"6bb3542\"}}");
        when(taskMapper.selectById(55L)).thenReturn(t);
        when(fieldMapper.selectList(any())).thenReturn(List.of());
        when(fileMapper.selectList(any())).thenReturn(List.of());

        BusiPrescriptionTaskVO vo = service.getById(55L);

        assertEquals("INVALIDATED", vo.getScientificValidity().get("status"));
        assertTrue(vo.getRecomputeRequired());
        assertEquals("6bb3542", vo.getAlgorithmSourceCommit());
        assertEquals("success", vo.getStatus());
    }

    @Test
    void delete_success_enqueuesCleanupJob_andDeletesDb() {
        BusiPrescriptionTask t = new BusiPrescriptionTask();
        t.setId(7L);
        t.setStatus(BusiTaskStatusEnum.SUCCESS.getCode());
        t.setAlgorithmMode("rgb");
        t.setZipPackage("{}");
        t.setArchiveManifest("{}");
        t.setCogTransfer("{}");
        t.setFarmId(77L);
        when(taskMapper.selectById(7L)).thenReturn(t);
        when(taskMapper.deleteById(7L)).thenReturn(1);

        service.delete(7L);

        verify(fieldMapper).delete(any());
        verify(fileMapper).delete(any());
        verify(taskMapper).deleteById(7L);
    }

    @Test
    void page_filtersByStatus() {
        when(taskMapper.selectPage(any(), any())).thenAnswer(inv -> {
            com.baomidou.mybatisplus.extension.plugins.pagination.Page<BusiPrescriptionTask> page = inv.getArgument(0);
            BusiPrescriptionTask t = new BusiPrescriptionTask();
            t.setId(9L);
            t.setTaskName("x");
            t.setStatus("draft");
            t.setAlgorithmMode("rgb");
            t.setFarmId(77L);
            page.setRecords(List.of(t));
            page.setTotal(1);
            return page;
        });
        BusiPrescriptionTaskQuery q = new BusiPrescriptionTaskQuery();
        q.setStatus("draft");
        PageResult<BusiPrescriptionTaskVO> page = service.page(q);
        assertEquals(1, page.getTotal());
        assertEquals(1, page.getRows().size());

        @SuppressWarnings("unchecked")
        ArgumentCaptor<LambdaQueryWrapper<BusiPrescriptionTask>> wrapperCaptor =
                ArgumentCaptor.forClass(LambdaQueryWrapper.class);
        verify(taskMapper).selectPage(any(), wrapperCaptor.capture());
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(new MybatisConfiguration(), "history-test"),
                BusiPrescriptionTask.class);
        String sql = wrapperCaptor.getValue().getSqlSegment();
        assertTrue(sql.contains("owner_user_id IS NOT NULL"));
        assertTrue(sql.contains("owner_resolution_status <>"));
        assertTrue(sql.contains("scope_status"));
    }

    @Test
    void addFile_requiresValidRole() {
        BusiPrescriptionTask t = new BusiPrescriptionTask();
        t.setId(1L);
        t.setStatus("draft");
        t.setFarmId(77L);
        when(taskMapper.selectById(1L)).thenReturn(t);
        BusiPrescriptionTaskFileBO bad = new BusiPrescriptionTaskFileBO();
        bad.setFileRole("nope");
        bad.setOriginalName("a.tif");
        bad.setStoragePath("/tmp/a.tif");
        assertThrows(IllegalArgumentException.class, () -> service.addFile(1L, bad));

        BusiPrescriptionTaskFileBO ok = new BusiPrescriptionTaskFileBO();
        ok.setFileRole("image");
        ok.setOriginalName("a.tif");
        ok.setStoragePath("/tmp/a.tif");
        Long fileId = service.addFile(1L, ok);
        assertNotNull(fileId);
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field f = target.getClass().getDeclaredField(name);
        f.setAccessible(true);
        f.set(target, value);
    }
}
