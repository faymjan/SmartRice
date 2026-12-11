package com.smartrice.gis.busi;

import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.prescription.PrescriptionTaskMaintenanceService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Date;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class PrescriptionTaskMaintenanceTest {
    final BusiPrescriptionTaskMapper mapper = mock(BusiPrescriptionTaskMapper.class);
    final PrescriptionAlgorithmConfig config = new PrescriptionAlgorithmConfig();
    final PrescriptionTaskMaintenanceService service = new PrescriptionTaskMaintenanceService();

    @BeforeEach void setup() {
        config.setRunningTimeoutMs(1_000);
        ReflectionTestUtils.setField(service, "busiPrescriptionTaskMapper", mapper);
        ReflectionTestUtils.setField(service, "prescriptionAlgorithmConfig", config);
    }

    @Test void runningTaskWithoutAnyClockFailsClosed() {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(1L);
        task.setStatus("running");
        when(mapper.selectById(1L)).thenReturn(task);

        assertTrue(service.markTimedOut(1L));
        assertEquals("failed", task.getStatus());
        assertNotNull(task.getAnalyzeEndTime());
        verify(mapper).updateById(task);
    }

    @Test void freshRunningTaskIsNotFailed() {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(2L);
        task.setStatus("running");
        task.setAnalyzeStartTime(new Date());
        when(mapper.selectById(2L)).thenReturn(task);

        assertFalse(service.markTimedOut(2L));
        assertEquals("running", task.getStatus());
        verify(mapper, never()).updateById(any(BusiPrescriptionTask.class));
    }
}
