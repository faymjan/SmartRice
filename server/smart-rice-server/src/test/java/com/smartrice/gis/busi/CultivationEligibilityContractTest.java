package com.smartrice.gis.busi;

import com.smartrice.gis.service.impl.CultivationSoilEligibilityServiceImpl;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class CultivationEligibilityContractTest {
    @Test void canonicalConsumedSoilVariablesAreTheOnlyRequiredGate() {
        assertEquals(List.of("organic_matter_g_per_kg","total_n_g_per_kg"),
                CultivationSoilEligibilityServiceImpl.REQUIRED_VARIABLES);
    }

    @Test void soilGateRunsBeforeAlgorithmInvocation() throws Exception {
        Path p=Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/PlantingPlanAnalyzeServiceImpl.java").normalize();
        String src=Files.readString(p, StandardCharsets.UTF_8);
        int gate = src.indexOf("cultivationSoilEligibilityService.requireAllReady(plan)");
        assertTrue(gate >= 0 && gate < src.indexOf("postJson(\"/analyze\""));
    }

    @Test void provenanceSchemaRejectsIncompleteInterpolation() throws Exception {
        String sql=Files.readString(Path.of("../SQL/phase_pr19_scope_model_correction.sql").normalize(),StandardCharsets.UTF_8);
        assertTrue(sql.contains("ck_cultivation_soil_provenance_complete"));
        assertTrue(sql.contains("source_sample_ids IS NOT NULL"));
        assertTrue(sql.contains("method_params IS NOT NULL"));
    }

    @Test void plantingPlanSupportsOneOrManyVisibleFieldsAndKeepsExecutionFailClosed() throws Exception {
        String backend = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/PlantingPlanServiceImpl.java").normalize(), StandardCharsets.UTF_8);
        String eligibility = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/CultivationSoilEligibilityServiceImpl.java").normalize(), StandardCharsets.UTF_8);
        String page = Files.readString(Path.of("../../web/src/views/Screen/planting-plan/index.vue").normalize(), StandardCharsets.UTF_8);
        String selector = Files.readString(Path.of("../../web/src/views/Screen/planting-plan/components/PlanOverviewPanel.vue").normalize(), StandardCharsets.UTF_8);

        assertFalse(backend.contains("fieldIds.size() != 1"));
        assertFalse(backend.contains("栽培处方必须且只能选择一个真实田块"));
        assertTrue(backend.contains("primarySoilSampleService.find(field.getId())"));
        assertFalse(eligibility.contains("rows.size()!=1"));
        assertTrue(eligibility.contains("批量预检未全部通过，整批不提交"));
        assertTrue(page.contains("getSoilFieldList()"));
        assertTrue(page.contains("preflightCultivationBatch"));
        assertFalse(page.contains("selectedFields.value.length !== 1"));
        assertTrue(selector.contains("data-testid=\"cultivation-field-multi-select\""));
        assertTrue(selector.contains("multiple"));
    }
}
