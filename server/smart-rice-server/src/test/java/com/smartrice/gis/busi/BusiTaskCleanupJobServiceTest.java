package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiTaskCleanupJobMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import com.smartrice.gis.models.enums.busi.BusiCleanupJobStatusEnum;
import com.smartrice.gis.service.busi.BusiTaskCleanupSnapshotBuilder;
import com.smartrice.gis.service.busi.impl.BusiTaskCleanupJobServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import org.mockito.Mockito;

class BusiTaskCleanupJobServiceTest {

    private BusiTaskCleanupJobMapper jobMapper;
    private BusiTaskCleanupJobServiceImpl service;
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final AtomicLong idSeq = new AtomicLong(5000);

    @BeforeEach
    void setUp() throws Exception {
        jobMapper = mock(BusiTaskCleanupJobMapper.class);
        service = new BusiTaskCleanupJobServiceImpl();
        inject(service, "jobMapper", jobMapper);
        inject(service, "objectMapper", objectMapper);
        when(jobMapper.insert(any(BusiTaskCleanupJob.class))).thenAnswer(inv -> {
            BusiTaskCleanupJob j = inv.getArgument(0);
            j.setId(idSeq.incrementAndGet());
            return 1;
        });
    }

    @Test
    void enqueue_writesPendingWithSnapshot() {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(99L);
        task.setAlgorithmMode("satellite");
        task.setZipPackage("{\"zip\":{\"objectKey\":\"prescription/99/dji.zip\"}}");

        Long jobId = service.enqueueFromTask(task, "F:/data/prescription-upload");
        assertNotNull(jobId);
        verify(jobMapper).insert(Mockito.<BusiTaskCleanupJob>argThat(j ->
                BusiCleanupJobStatusEnum.PENDING.getCode().equals(j.getStatus())
                        && Long.valueOf(99L).equals(j.getTaskId())
                        && j.getSnapshot() != null
                        && j.getSnapshot().contains("taskHome")
                        && j.getSnapshot().contains("dji.zip")));
    }

    @Test
    void snapshot_roundTripTaskFields() {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(7L);
        task.setAlgorithmMode("rgb");
        task.setAlgorithmRunId(88L);
        task.setAlgorithmTaskId("prog-1");
        Map<String, Object> snap = BusiTaskCleanupSnapshotBuilder.build(task, "F:/data/prescription-upload");
        String json = BusiTaskCleanupSnapshotBuilder.toJson(objectMapper, snap);
        BusiPrescriptionTask restored = BusiTaskCleanupSnapshotBuilder.toTransientTask(objectMapper, json);
        assertEquals(7L, restored.getId());
        assertEquals("rgb", restored.getAlgorithmMode());
        assertEquals(88L, restored.getAlgorithmRunId());
        assertEquals("F:/data/prescription-upload",
                BusiTaskCleanupSnapshotBuilder.uploadTempDirOf(objectMapper, json));
    }

    @Test
    void markFailedOrRetry_exceedsMax_setsFailed() {
        BusiTaskCleanupJob current = new BusiTaskCleanupJob();
        current.setId(1L);
        current.setTaskId(2L);
        current.setAttempt(3);
        current.setMaxAttempt(3);
        current.setStatus(BusiCleanupJobStatusEnum.RUNNING.getCode());
        when(jobMapper.selectById(1L)).thenReturn(current);

        service.markFailedOrRetry(1L, "disk locked TEST_SECRET_PASSWORD_9f31");
        verify(jobMapper).updateById(Mockito.<BusiTaskCleanupJob>argThat(p ->
                BusiCleanupJobStatusEnum.FAILED.getCode().equals(p.getStatus())
                        && "CLEANUP_FAILURE".equals(p.getLastError())));
    }

    @Test
    void retryFailed_onlyFromFailed() {
        BusiTaskCleanupJob current = new BusiTaskCleanupJob();
        current.setId(3L);
        current.setStatus(BusiCleanupJobStatusEnum.SUCCEEDED.getCode());
        when(jobMapper.selectById(3L)).thenReturn(current);
        assertThrows(BusinessException.class, () -> service.retryFailed(3L));
    }

    @Test
    void forceUri_presentInCleanupHelperSource() throws Exception {
        Path src = Path.of("..", "smart-rice-business", "src", "main", "java", "com", "smartrice",
                "gis", "service", "busi", "BusiPrescriptionTaskCleanupHelper.java")
                .toAbsolutePath().normalize();
        String text = Files.readString(src);
        assertTrue(text.contains("force=true"));
    }

    @Test
    void ddlFile_definesCleanupJobTable() throws Exception {
        Path sql = Path.of("..", "SQL", "busi", "create_busi_task_cleanup_job.sql")
                .toAbsolutePath().normalize();
        String text = Files.readString(sql);
        assertTrue(text.contains("busi_task_cleanup_job"));
        assertTrue(text.contains("pending"));
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field f = target.getClass().getDeclaredField(name);
        f.setAccessible(true);
        f.set(target, value);
    }
}
