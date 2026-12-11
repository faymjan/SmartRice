package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.models.vo.SoilNutrientVO;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.service.PrimarySoilSampleService;
import com.smartrice.gis.service.impl.PlantingPlanAnalyzeServiceImpl;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class CultivationOptionalMoisturePayloadTest {
    @Test void canonicalPayloadPreservesNullInsteadOfInventingMoisture() throws Exception {
        var sample=new SoilNutrientVO(); sample.setId(1L); sample.setAssignmentType("IN_FIELD_MEASURED");
        sample.setOrganicMatterGKg(new BigDecimal("12")); sample.setTotalNGKg(new BigDecimal("1"));
        var readiness=new PrimarySoilSampleService().executionReadiness(1L,sample);
        var payload=new LinkedHashMap<String,Object>();
        var method=PlantingPlanAnalyzeServiceImpl.class.getDeclaredMethod("attachSoilPayload",Map.class,CultivationSoilEligibilityVO.class);
        method.setAccessible(true);method.invoke(new PlantingPlanAnalyzeServiceImpl(),payload,readiness);
        var soil=(Map<?,?>)payload.get("externalSoil");
        assertTrue(soil.containsKey("moisture_g_per_kg"));assertNull(soil.get("moisture_g_per_kg"));
        assertEquals(12d,soil.get("organic_matter_g_per_kg"));assertEquals(1d,soil.get("total_n_g_per_kg"));
        assertTrue(new ObjectMapper().readTree(new ObjectMapper().writeValueAsString(payload))
                .path("externalSoil").path("moisture_g_per_kg").isNull());
    }
}
