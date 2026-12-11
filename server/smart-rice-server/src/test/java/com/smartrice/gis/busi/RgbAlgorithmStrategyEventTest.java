package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.facade.RgbAlgorithmStrategy;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageActions;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.service.ToolEligibilityService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

/**
 * A3/A4：入站事件回写 busi_prescription_task（含 succeeded manifest）。
 */
class RgbAlgorithmStrategyEventTest {

    private BusiPrescriptionTaskMapper taskMapper;
    private RgbAlgorithmStrategy strategy;

    @BeforeEach
    void setUp() throws Exception {
        taskMapper = mock(BusiPrescriptionTaskMapper.class);
        strategy = new RgbAlgorithmStrategy();
        ToolEligibilityService toolEligibilityService = mock(ToolEligibilityService.class);
        inject(strategy, "taskMapper", taskMapper);
        inject(strategy, "objectMapper", new ObjectMapper());
        inject(strategy, "toolEligibilityService", toolEligibilityService);
    }

    @Test
    void onEvent_progress_updatesRunningProgress() {
        AlgorithmMessageEnvelope env = base("2001", AlgorithmMessageActions.PROGRESS);
        env.setProgress(55);
        env.setMessage("计算中");
        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        BusiPrescriptionTask patch = cap.getValue();
        assertEquals(2001L, patch.getId());
        assertEquals(BusiTaskStatusEnum.RUNNING.getCode(), patch.getStatus());
        assertEquals(55, patch.getProgress());
        assertEquals("计算中", patch.getProgressMessage());
    }

    @Test
    void onEvent_succeeded_setsSuccessAndRunId() {
        AlgorithmMessageEnvelope env = base("2002", AlgorithmMessageActions.SUCCEEDED);
        env.setProgress(100);
        env.setRunId("8888");
        env.setMessage("完成");
        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        BusiPrescriptionTask patch = cap.getValue();
        assertEquals(BusiTaskStatusEnum.SUCCESS.getCode(), patch.getStatus());
        assertEquals(100, patch.getProgress());
        assertEquals(8888L, patch.getAlgorithmRunId());
        assertEquals("", patch.getErrorMessage());
        assertNotNull(patch.getAnalyzeEndTime());
    }

    @Test
    void onEvent_succeeded_withResult_writesManifest() throws Exception {
        AlgorithmMessageEnvelope env = base("2004", AlgorithmMessageActions.SUCCEEDED);
        env.setRunId("99");
        Map<String, Object> result = new HashMap<>();
        result.put("task_dir", "2004");
        result.put("mode", "rgb");
        result.put("mapService", Map.of(
                "wmsUrl", "http://localhost/geoserver/wms",
                "layerName", "rx_demo"));
        result.put("mapServices", List.of(Map.of(
                "layerKind", "prescription_map",
                "wmsUrl", "http://localhost/geoserver/wms")));
        env.setPayload(Map.of("runId", "99", "result", result));

        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        BusiPrescriptionTask patch = cap.getValue();
        assertNotNull(patch.getArtifactManifest());
        assertTrue(patch.getArtifactManifest().contains("/business/busi/prescription-task/2004/download/tif"));
        assertTrue(patch.getArtifactManifest().contains("wmsUrl"));
        assertNotNull(patch.getResultJson());
        assertEquals("rgb", patch.getExecutionMode());
    }

    @Test
    void onEvent_failed_setsFailed() {
        AlgorithmMessageEnvelope env = base("2003", AlgorithmMessageActions.FAILED);
        env.setMessage("boom");
        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        assertEquals(BusiTaskStatusEnum.FAILED.getCode(), cap.getValue().getStatus());
        assertEquals("boom", cap.getValue().getErrorMessage());
    }

    @Test
    void onEvent_ignoresSucceededAfterTerminalFailed() {
        BusiPrescriptionTask existing = new BusiPrescriptionTask();
        existing.setId(2005L);
        existing.setStatus(BusiTaskStatusEnum.FAILED.getCode());
        when(taskMapper.selectById(2005L)).thenReturn(existing);

        AlgorithmMessageEnvelope env = base("2005", AlgorithmMessageActions.SUCCEEDED);
        strategy.onEvent(env);

        verify(taskMapper, never()).updateById(any(BusiPrescriptionTask.class));
    }

    private static AlgorithmMessageEnvelope base(String taskId, String action) {
        AlgorithmMessageEnvelope env = new AlgorithmMessageEnvelope();
        env.setMessageId("m1");
        env.setType(AlgorithmModeTypeMapper.TYPE_RGB);
        env.setAction(action);
        env.setPlatformTaskId(taskId);
        env.setTs(1L);
        return env;
    }

    private static void inject(Object target, String field, Object value) throws Exception {
        var f = target.getClass().getDeclaredField(field);
        f.setAccessible(true);
        f.set(target, value);
    }
}
