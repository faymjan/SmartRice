package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.soilFieldFarmingRecord.SoilFieldFarmingRecordBO;
import com.smartrice.gis.models.bo.soilFieldMetricHistory.SoilFieldMetricHistoryBO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.impl.SoilFieldFarmingRecordServiceImpl;
import com.smartrice.gis.service.impl.SoilFieldMetricHistoryServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

class FarmSpecificContextGateTest {
    private FarmScopeService farmScopeService;

    @BeforeEach
    void setUp() {
        farmScopeService = mock(FarmScopeService.class);
        doThrow(new BusinessException(422, "FARM_CONTEXT_REQUIRED: 当前功能需要已关联农场的田块"))
                .when(farmScopeService).requireFarmLinkedField(1L);
    }

    @Test
    void farmOperationCreateRequiresFarmContext() throws Exception {
        SoilFieldFarmingRecordServiceImpl service = new SoilFieldFarmingRecordServiceImpl();
        inject(service, "farmScopeService", farmScopeService);
        SoilFieldFarmingRecordBO bo = new SoilFieldFarmingRecordBO();
        bo.setFieldId(1L);

        assertFarmContextRequired(assertThrows(BusinessException.class, () -> service.createRecord(bo)));
    }

    @Test
    void farmIndicatorWriteRequiresFarmContext() throws Exception {
        SoilFieldMetricHistoryServiceImpl service = new SoilFieldMetricHistoryServiceImpl();
        inject(service, "farmScopeService", farmScopeService);
        SoilFieldMetricHistoryBO bo = new SoilFieldMetricHistoryBO();
        bo.setFieldId(1L);
        bo.setMetricCode("lai");

        assertFarmContextRequired(assertThrows(BusinessException.class, () -> service.createHistory(bo)));
    }

    private void assertFarmContextRequired(BusinessException error) {
        assertEquals(422, error.getCode());
        assertTrue(error.getMessage().contains("FARM_CONTEXT_REQUIRED"));
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }
}
