package com.smartrice.gis.busi;

import com.smartrice.gis.models.vo.SoilNutrientVO;
import com.smartrice.gis.service.PrimarySoilSampleService;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.*;

class PrimarySoilSampleServiceTest {
    @Test void missingOptionalMoistureAllowsExecutionWithoutInventingValue() {
        var sample=sample("IN_FIELD_MEASURED");
        var result=new PrimarySoilSampleService().executionReadiness(1L,sample);
        assertEquals(6,result.getVariables().size());
        assertEquals("READY_PRIMARY_SAMPLE",result.getStatus());
        assertTrue(result.getMissingVariables().isEmpty());
        assertTrue(result.getFailedInterpolationVariables().isEmpty());
        assertEquals("OPTIONAL_MISSING",result.getVariables().get("moisture_g_per_kg").getStatus());
        assertNull(result.getVariables().get("moisture_g_per_kg").getValue());
        assertEquals(500,result.getVariables().get("total_p_mg_per_kg").getValue());
        assertEquals(5,result.getMeasuredVariables().size());
    }
    @Test void redistributionRetainsIdentityAndNeverClaimsInFieldMeasurement() {
        var result=new PrimarySoilSampleService().executionReadiness(2L,sample("REDISTRIBUTED_SURPLUS_REAL_SAMPLE"));
        assertTrue(result.getMeasuredVariables().isEmpty());
        assertTrue(result.getInterpolatedVariables().isEmpty());
        result.getVariables().values().forEach(v -> {
            assertEquals(java.util.List.of(10L),v.getSourceSampleIds());
            assertEquals("REDISTRIBUTED_SURPLUS_REAL_SAMPLE",v.getMethodParams().get("assignmentType"));
            assertEquals("2",v.getMethodParams().get("fieldId"));
            assertNull(v.getInterpolationMethod());
        });
    }
    @Test void everyOtherMissingRequiredValueStillFailsClosed() {
        var setters = java.util.List.<java.util.function.Consumer<SoilNutrientVO>>of(
                s -> s.setOrganicMatterGKg(null), s -> s.setTotalNGKg(null),
                s -> s.setTotalPGKg(null), s -> s.setTotalKGKg(null), s -> s.setPh(null));
        var names = java.util.List.of("organic_matter_g_per_kg", "total_n_g_per_kg",
                "total_p_mg_per_kg", "total_k_mg_per_kg", "ph");
        for (int i=0; i<setters.size(); i++) {
            var input = sample("IN_FIELD_MEASURED"); setters.get(i).accept(input);
            var result = new PrimarySoilSampleService().executionReadiness(1L,input);
            assertEquals("BLOCKED_MISSING_MEASURED_INPUTS",result.getStatus());
            assertEquals(java.util.List.of(names.get(i)),result.getMissingVariables());
            assertNull(result.getVariables().get("moisture_g_per_kg").getValue());
        }
    }
    private SoilNutrientVO sample(String type) {
        var n=new SoilNutrientVO(); n.setId(10L); n.setPrimarySample(true); n.setAssignmentType(type);
        n.setOrganicMatterGKg(new BigDecimal("12")); n.setTotalNGKg(new BigDecimal("1"));
        n.setTotalPGKg(new BigDecimal("0.5")); n.setTotalKGKg(new BigDecimal("18")); n.setPh(new BigDecimal("7"));
        n.setAssignmentPolicy("USER_DIRECTED_SOIL_SAMPLE_REALLOCATION_V1");
        return n;
    }
}
