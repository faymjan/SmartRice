package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.facade.SatelliteAlgorithmStrategy;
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

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

/**
 * P0：卫星事件回写；取消终态后忽略晚到 progress/succeeded。
 */
class SatelliteAlgorithmStrategyEventTest {

    private BusiPrescriptionTaskMapper taskMapper;
    private SatelliteAlgorithmStrategy strategy;

    @BeforeEach
    void setUp() throws Exception {
        taskMapper = mock(BusiPrescriptionTaskMapper.class);
        strategy = new SatelliteAlgorithmStrategy();
        inject(strategy, "taskMapper", taskMapper);
        inject(strategy, "objectMapper", new ObjectMapper());
        inject(strategy, "toolEligibilityService", mock(ToolEligibilityService.class));
    }

    @Test
    void onEvent_cancelled_setsCancelled() {
        AlgorithmMessageEnvelope env = base("4001", AlgorithmMessageActions.CANCELLED);
        env.setMessage("cancelled");
        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        assertEquals(BusiTaskStatusEnum.CANCELLED.getCode(), cap.getValue().getStatus());
        assertEquals("cancelled", cap.getValue().getErrorMessage());
    }

    @Test
    void onEvent_ignoresSucceededAfterTerminalCancelled() {
        BusiPrescriptionTask existing = new BusiPrescriptionTask();
        existing.setId(4002L);
        existing.setStatus(BusiTaskStatusEnum.CANCELLED.getCode());
        when(taskMapper.selectById(4002L)).thenReturn(existing);

        AlgorithmMessageEnvelope env = base("4002", AlgorithmMessageActions.SUCCEEDED);
        env.setProgress(100);
        strategy.onEvent(env);

        verify(taskMapper, never()).updateById(any(BusiPrescriptionTask.class));
    }

    @Test
    void onEvent_ignoresProgressAfterTerminalFailed() {
        BusiPrescriptionTask existing = new BusiPrescriptionTask();
        existing.setId(4003L);
        existing.setStatus(BusiTaskStatusEnum.FAILED.getCode());
        when(taskMapper.selectById(4003L)).thenReturn(existing);

        AlgorithmMessageEnvelope env = base("4003", AlgorithmMessageActions.PROGRESS);
        env.setProgress(80);
        strategy.onEvent(env);

        verify(taskMapper, never()).updateById(any(BusiPrescriptionTask.class));
    }

    @Test
    void onEvent_succeeded_clearsPreviousError() {
        AlgorithmMessageEnvelope env = base("4004", AlgorithmMessageActions.SUCCEEDED);
        env.setMessage("done");
        strategy.onEvent(env);

        ArgumentCaptor<BusiPrescriptionTask> cap = ArgumentCaptor.forClass(BusiPrescriptionTask.class);
        verify(taskMapper).updateById(cap.capture());
        assertEquals(BusiTaskStatusEnum.SUCCESS.getCode(), cap.getValue().getStatus());
        assertEquals("", cap.getValue().getErrorMessage());
    }

    private static AlgorithmMessageEnvelope base(String taskId, String action) {
        AlgorithmMessageEnvelope env = new AlgorithmMessageEnvelope();
        env.setMessageId("m1");
        env.setType(AlgorithmModeTypeMapper.TYPE_SATELLITE);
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
