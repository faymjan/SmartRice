package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SamplingDatasetMapper;
import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.domain.TbSoilField;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.impl.SamplingDatasetServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class SamplingDatasetServiceTest {
    private SamplingDatasetServiceImpl service;
    private SamplingDatasetMapper mapper;
    private SoilFieldMapper fields;
    private FarmScopeService farmScope;

    @BeforeEach
    void setUp() throws Exception {
        service = new SamplingDatasetServiceImpl();
        mapper = mock(SamplingDatasetMapper.class);
        fields = mock(SoilFieldMapper.class);
        farmScope = mock(FarmScopeService.class);
        inject("mapper", mapper);
        inject("soilFieldMapper", fields);
        inject("farmScopeService", farmScope);
        inject("objectMapper", new ObjectMapper().findAndRegisterModules());
        when(farmScope.requireFarmLinkedField(10L)).thenReturn(7L);
        when(farmScope.currentUserId()).thenReturn(99L);
        TbSoilField field = new TbSoilField();
        field.setId(10L);
        field.setFarmId(7L);
        when(fields.selectById(10L)).thenReturn(field);
        when(mapper.insert(any(SamplingDataset.class))).thenReturn(1);
    }

    @Test
    void creationPersistsExplicitFarmFieldAndProvenance() {
        SamplingDataset result = service.createAndFinalize(10L, List.of(point(10L, LocalDate.of(2026, 9, 8))));

        assertEquals(7L, result.getFarmId());
        assertEquals(10L, result.getFieldId());
        assertEquals("survey-ledger-2026", result.getDatasetName());
        assertEquals(99L, result.getCreatedBy());
        assertTrue(result.getProvenance().contains("survey-ledger-2026"));
        verify(mapper).insert(result);
    }

    @Test
    void inconsistentBatchMetadataOrCrossFieldPointIsRejected() {
        SoilNutrientBO first = point(10L, LocalDate.of(2026, 9, 8));
        SoilNutrientBO second = point(10L, LocalDate.of(2026, 9, 9));
        assertThrows(BusinessException.class, () -> service.createAndFinalize(10L, List.of(first, second)));

        SoilNutrientBO crossField = point(11L, LocalDate.of(2026, 9, 8));
        assertThrows(BusinessException.class, () -> service.createAndFinalize(10L, List.of(crossField)));
        verify(mapper, never()).insert(any(SamplingDataset.class));
    }

    @Test
    void crossFarmDatasetAndEmptyDatasetFailClosed() {
        SamplingDataset crossFarm = dataset(8L, 3);
        when(mapper.selectActiveForField(100L, 10L)).thenReturn(crossFarm);
        assertThrows(BusinessException.class, () -> service.requireActiveForField(100L, 10L));

        SamplingDataset empty = dataset(7L, 1);
        when(mapper.selectActiveForField(101L, 10L)).thenReturn(empty);
        when(mapper.countBoundPoints(101L, 10L)).thenReturn(0L);
        assertThrows(BusinessException.class, () -> service.requireActiveForField(101L, 10L));

        when(mapper.countBoundPoints(100L, 10L)).thenReturn(1L);
        assertFalse(service.toVo(dataset(7L, 3)).isValidForCultivation());
    }

    @Test
    void datasetDetailAlwaysRunsFieldAuthorization() {
        SamplingDataset value = dataset(7L, 3);
        when(mapper.selectById(100L)).thenReturn(value);
        when(mapper.countBoundPoints(100L, 10L)).thenReturn(3L);
        service.detail(100L);
        verify(farmScope).requireFieldAccess(7L, 10L);
    }

    private SoilNutrientBO point(Long fieldId, LocalDate date) {
        SoilNutrientBO value = new SoilNutrientBO();
        value.setFieldId(fieldId);
        value.setRawNo(1L);
        value.setLongitude(BigDecimal.valueOf(121.1));
        value.setLatitude(BigDecimal.valueOf(31.1));
        value.setOrganicMatterGKg(BigDecimal.valueOf(25));
        value.setTotalNGKg(BigDecimal.valueOf(1.6));
        value.setSamplingDate(date);
        value.setSourceType("AUTHORITATIVE_IMPORT");
        value.setSourceReference("survey-ledger-2026");
        return value;
    }

    private SamplingDataset dataset(Long farmId, int pointCount) {
        SamplingDataset value = new SamplingDataset();
        value.setId(100L);
        value.setFarmId(farmId);
        value.setFieldId(10L);
        value.setDatasetName("verified dataset");
        value.setPointCount(pointCount);
        value.setStatus("ACTIVE");
        value.setValidationStatus("VALID");
        return value;
    }

    private void inject(String name, Object value) throws Exception {
        Field field = SamplingDatasetServiceImpl.class.getDeclaredField(name);
        field.setAccessible(true);
        field.set(service, value);
    }
}
