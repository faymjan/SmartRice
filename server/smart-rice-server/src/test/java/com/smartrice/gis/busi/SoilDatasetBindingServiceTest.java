package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SoilFieldSamplingBindingMapper;
import com.smartrice.gis.models.bo.cultivation.SoilDatasetBindingBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.domain.SoilFieldSamplingBinding;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.impl.SoilDatasetBindingServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class SoilDatasetBindingServiceTest {
    private SoilDatasetBindingServiceImpl service;
    private SoilFieldSamplingBindingMapper mapper;
    private SamplingDatasetService datasets;
    private FarmScopeService farmScope;

    @BeforeEach void setUp() throws Exception {
        service = new SoilDatasetBindingServiceImpl();
        mapper = mock(SoilFieldSamplingBindingMapper.class);
        datasets = mock(SamplingDatasetService.class);
        farmScope = mock(FarmScopeService.class);
        inject("mapper", mapper); inject("datasets", datasets); inject("farmScopeService", farmScope);
        when(farmScope.currentUserId()).thenReturn(99L);
        when(farmScope.requireFarmLinkedField(10L)).thenReturn(7L);
        when(datasets.requireActiveForField(anyLong(), eq(10L))).thenReturn(dataset(100L));
        when(mapper.insert(any(SoilFieldSamplingBinding.class))).thenReturn(1);
    }

    @Test void explicitBindPersistsFarmDatasetAndProvenance() {
        SoilDatasetBindingVO out = service.bind(10L, request(100L));
        assertEquals(100L, out.getDatasetId());
        verify(mapper).insert(argThat((SoilFieldSamplingBinding row) -> row.getFarmId().equals(7L)
                && row.getFieldId().equals(10L)
                && "EXPLICIT_USER".equals(row.getProvenanceType())
                && "UI_ACTION".equals(row.getProvenanceReference())));
    }

    @Test void rebindDeactivatesThenLinksHistory() {
        SoilFieldSamplingBinding old = new SoilFieldSamplingBinding(); old.setId(1L); old.setSamplingDatasetId(90L);
        when(mapper.selectActiveByField(10L)).thenReturn(old);
        service.bind(10L, request(100L));
        verify(mapper).deactivateCurrent(10L, null);
        verify(mapper).linkReplacement(eq(1L), anyLong());
    }

    @Test void unsupportedOrMissingProvenanceIsRejected() {
        SoilDatasetBindingBO request = request(100L); request.setProvenanceType("GUESSED");
        assertThrows(BusinessException.class, () -> service.bind(10L, request));
        verifyNoInteractions(datasets);
    }

    @Test void unauthorizedOrCrossFarmDatasetIsRejectedBeforePersistence() {
        when(datasets.requireActiveForField(100L, 10L)).thenThrow(new BusinessException(422, "cross farm"));
        assertThrows(BusinessException.class, () -> service.bind(10L, request(100L)));
        verify(mapper, never()).insert(any(SoilFieldSamplingBinding.class));
    }

    private SoilDatasetBindingBO request(Long datasetId) {
        SoilDatasetBindingBO bo = new SoilDatasetBindingBO(); bo.setDatasetId(datasetId);
        bo.setProvenanceType("EXPLICIT_USER"); bo.setProvenanceReference("UI_ACTION"); return bo;
    }
    private SamplingDataset dataset(Long id) {
        SamplingDataset value = new SamplingDataset(); value.setId(id); value.setFarmId(7L); value.setFieldId(10L);
        value.setDatasetName("2024 survey"); value.setPointCount(3); value.setSourceType("IMPORT");
        value.setSourceReference("survey-2024"); return value;
    }
    private void inject(String name, Object value) throws Exception {
        Field field = SoilDatasetBindingServiceImpl.class.getDeclaredField(name);
        field.setAccessible(true); field.set(service, value);
    }
}
