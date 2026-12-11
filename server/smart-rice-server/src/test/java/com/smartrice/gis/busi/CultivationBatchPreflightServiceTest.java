package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.cultivation.CultivationBatchPreflightBO;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.vo.CultivationBatchPreflightVO;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import com.smartrice.gis.service.CultivationSoilEligibilityService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import com.smartrice.gis.service.impl.CultivationBatchPreflightServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CultivationBatchPreflightServiceTest {
    private CultivationBatchPreflightServiceImpl service;
    private SamplingDatasetService datasets;
    private SoilDatasetBindingService bindings;
    private CultivationSoilEligibilityService eligibility;
    private com.smartrice.gis.service.PrimarySoilSampleService primarySamples;

    @BeforeEach void setUp() throws Exception {
        service = new CultivationBatchPreflightServiceImpl();
        datasets = mock(SamplingDatasetService.class); bindings = mock(SoilDatasetBindingService.class);
        eligibility = mock(CultivationSoilEligibilityService.class);
        inject("datasets", datasets); inject("bindings", bindings); inject("eligibility", eligibility);
        primarySamples = mock(com.smartrice.gis.service.PrimarySoilSampleService.class);
        inject("primarySamples", primarySamples);
        inject("authorization", mock(FarmScopeService.class));
        when(bindings.requireCurrent(anyLong())).thenAnswer(a -> binding(a.getArgument(0, Long.class)));
        when(datasets.requireActiveForField(anyLong(), anyLong())).thenAnswer(a -> dataset(a.getArgument(0, Long.class), a.getArgument(1, Long.class)));
        when(eligibility.evaluate(anyLong(), anyLong(), eq(false))).thenAnswer(a -> ready(a.getArgument(0, Long.class)));
    }

    @Test void distinctPerFieldBindingsPassTogether() {
        CultivationBatchPreflightVO out = service.preflight(request(11L, 22L));
        assertTrue(out.isBatchSubmitAllowed()); assertEquals(2, out.getReadyFieldCount());
        assertEquals(1011L, out.getFields().get(0).getSamplingDatasetId());
        assertEquals(1022L, out.getFields().get(1).getSamplingDatasetId());
    }

    @Test void oneMissingBindingRejectsWholeRequestBeforeAnyFallback() {
        when(bindings.requireCurrent(22L)).thenThrow(new BusinessException(422, "unbound"));
        CultivationBatchPreflightVO out = service.preflight(request(11L, 22L));
        assertFalse(out.isBatchSubmitAllowed()); assertEquals(1, out.getReadyFieldCount());
        assertEquals("FIELD_CONTEXT_INVALID", out.getFields().get(1).getStatus());
        verify(datasets, never()).listAvailable(anyLong());
    }

    @Test void clientCannotSubstituteAnotherDatasetForPersistedBinding() {
        CultivationBatchPreflightBO request = request(11L);
        request.getFields().get(0).setSamplingDatasetId(999L);
        CultivationBatchPreflightVO out = service.preflight(request);
        assertFalse(out.isBatchSubmitAllowed());
        assertEquals("DATASET_NOT_CURRENTLY_BOUND", out.getFields().get(0).getStatus());
        verify(eligibility, never()).evaluate(anyLong(), anyLong(), anyBoolean());
    }

    @Test void realPrimaryBindingSurvivesOtherMissingRequiredInputButCannotExecute() {
        var sample = new com.smartrice.gis.models.vo.SoilNutrientVO();
        sample.setId(101L); sample.setPrimarySample(true);
        sample.setAssignmentType("REDISTRIBUTED_SURPLUS_REAL_SAMPLE");
        when(primarySamples.find(11L)).thenReturn(sample);
        when(primarySamples.executionReadiness(11L, sample)).thenReturn(new CultivationSoilEligibilityVO(
                11L, "BLOCKED_MISSING_MEASURED_INPUTS", List.of(), List.of(),
                List.of("organic_matter_g_per_kg"), List.of("organic_matter_g_per_kg"), Map.of()));
        var out = service.preflight(request(11L));
        assertFalse(out.isBatchSubmitAllowed());
        assertEquals(0, out.getReadyFieldCount());
        assertEquals(101L, out.getFields().get(0).getPrimarySample().getId());
        assertEquals("BLOCKED_MISSING_MEASURED_INPUTS", out.getFields().get(0).getStatus());
        verifyNoInteractions(bindings, datasets, eligibility);
    }

    @Test void readyPrimaryBindingsCountPerFieldAndAllowWholeBatch() {
        when(primarySamples.find(anyLong())).thenAnswer(invocation -> {
            var sample = new com.smartrice.gis.models.vo.SoilNutrientVO();
            sample.setId(invocation.getArgument(0, Long.class) + 1000L);
            sample.setPrimarySample(true);
            return sample;
        });
        when(primarySamples.executionReadiness(anyLong(), any())).thenAnswer(invocation ->
                ready(invocation.getArgument(0, Long.class)));

        var out = service.preflight(request(11L, 22L));

        assertTrue(out.isBatchSubmitAllowed());
        assertEquals(2, out.getReadyFieldCount());
        assertTrue(out.getFields().stream().allMatch(row -> row.getBlockedReason() == null));
        verifyNoInteractions(bindings, datasets, eligibility);
    }
    @Test void singleAndMultiFieldNullMoistureUseRealReadinessAndPreserveAllOrNone() {
        when(primarySamples.find(anyLong())).thenAnswer(invocation -> {
            var sample = new com.smartrice.gis.models.vo.SoilNutrientVO();
            sample.setId(invocation.getArgument(0, Long.class) + 1000L);
            sample.setPrimarySample(true); sample.setAssignmentType("IN_FIELD_MEASURED");
            sample.setOrganicMatterGKg(new java.math.BigDecimal("12"));
            sample.setTotalNGKg(new java.math.BigDecimal("1"));
            sample.setTotalPGKg(new java.math.BigDecimal("0.5"));
            sample.setTotalKGKg(new java.math.BigDecimal("18"));
            sample.setPh(new java.math.BigDecimal("7")); return sample;
        });
        when(primarySamples.executionReadiness(anyLong(), any())).thenAnswer(invocation ->
                new com.smartrice.gis.service.PrimarySoilSampleService().executionReadiness(
                        invocation.getArgument(0), invocation.getArgument(1)));
        for (var request : List.of(request(11L), request(11L,22L))) {
            var out = service.preflight(request);
            assertTrue(out.isBatchSubmitAllowed());
            assertEquals(request.getFields().size(),out.getReadyFieldCount());
            out.getFields().forEach(row -> {
                assertNull(row.getBlockedReason());
                assertNull(row.getSoilExecutionReadiness().getVariables().get("moisture_g_per_kg").getValue());
                assertFalse(row.getSoilExecutionReadiness().getMeasuredVariables().contains("moisture_g_per_kg"));
            });
        }
        var invalid = primarySamples.find(22L); invalid.setTotalNGKg(null);
        when(primarySamples.find(22L)).thenReturn(invalid);
        var blocked = service.preflight(request(11L,22L));
        assertFalse(blocked.isBatchSubmitAllowed()); assertEquals(1,blocked.getReadyFieldCount());
        assertEquals(List.of("total_n_g_per_kg"),blocked.getFields().get(1).getSoilExecutionReadiness().getMissingVariables());
        verifyNoInteractions(bindings,datasets,eligibility);
    }

    @Test void duplicatedPrimaryIdentityFailsClosedEvenWithTwoFields() {
        var sample = new com.smartrice.gis.models.vo.SoilNutrientVO(); sample.setId(101L);
        when(primarySamples.find(anyLong())).thenReturn(sample);
        when(primarySamples.executionReadiness(anyLong(), eq(sample))).thenReturn(new CultivationSoilEligibilityVO(
                11L, "BLOCKED_MISSING_MEASURED_INPUTS", List.of(), List.of(),
                List.of("total_n_g_per_kg"), List.of("total_n_g_per_kg"), Map.of()));
        var out = service.preflight(request(11L, 22L));
        assertFalse(out.isBatchSubmitAllowed());
        assertEquals("DUPLICATE_PRIMARY_SAMPLE", out.getFields().get(1).getStatus());
        verifyNoInteractions(bindings, datasets, eligibility);
    }

    private CultivationBatchPreflightBO request(Long... fieldIds) {
        CultivationBatchPreflightBO request = new CultivationBatchPreflightBO(); request.setFarmId(7L);
        request.setFields(java.util.Arrays.stream(fieldIds).map(id -> {
            CultivationBatchPreflightBO.FieldSelection row = new CultivationBatchPreflightBO.FieldSelection();
            row.setFieldId(id); row.setSamplingDatasetId(1000L + id); return row;
        }).toList()); return request;
    }
    private SoilDatasetBindingVO binding(Long fieldId) {
        SoilDatasetBindingVO value = new SoilDatasetBindingVO(); value.setFarmId(7L); value.setFieldId(fieldId);
        value.setDatasetId(1000L + fieldId); value.setValidForCultivation(true); return value;
    }
    private SamplingDataset dataset(Long datasetId, Long fieldId) {
        SamplingDataset value = new SamplingDataset(); value.setId(datasetId); value.setFarmId(7L); value.setFieldId(fieldId);
        value.setPointCount(3); value.setStatus("ACTIVE"); value.setValidationStatus("VALID"); return value;
    }
    private CultivationSoilEligibilityVO ready(Long fieldId) {
        return new CultivationSoilEligibilityVO(fieldId, "READY_MEASURED", List.of(), List.of(), List.of(), List.of(), Map.of());
    }
    private void inject(String name, Object value) throws Exception {
        Field field = CultivationBatchPreflightServiceImpl.class.getDeclaredField(name);
        field.setAccessible(true); field.set(service, value);
    }
}
