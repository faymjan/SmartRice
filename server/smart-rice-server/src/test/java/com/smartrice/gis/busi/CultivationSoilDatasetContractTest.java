package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class CultivationSoilDatasetContractTest {
    @Test void migrationIsRegisteredConstrainedAndNeverGuessesHistory() throws Exception {
        String sql = read("../SQL/cultivation_multi_field_prescription_v1.sql");
        String manifest = read("../SQL/migrations.json");
        assertTrue(manifest.contains("20260908_01_cultivation_soil_dataset_binding"));
        assertTrue(manifest.contains("20260911_01_rename_primary_farm_display"));
        assertTrue(sql.contains("soil_field_sampling_binding"));
        assertTrue(sql.contains("uk_soil_field_sampling_binding_active"));
        assertTrue(sql.contains("fk_soil_field_sampling_binding_dataset"));
        assertTrue(sql.contains("fk_planting_plan_field_sampling_dataset"));
        assertTrue(sql.contains("VALIDATE CONSTRAINT"));
        assertFalse(sql.toLowerCase().contains("st_distance"));
        assertFalse(sql.toLowerCase().contains("st_contains"));
    }

    @Test void apiAndFrontendExposeExplicitBindingWithoutDefaultFallback() throws Exception {
        String controller = read("../smart-rice-business/src/main/java/com/smartrice/gis/web/business/PlantingPlanController.java");
        String planService = read("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/PlantingPlanServiceImpl.java");
        String eligibility = read("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/CultivationSoilEligibilityServiceImpl.java");
        String frontendApi = read("../../web/src/api/business/planting-plan/index.ts");
        String frontendPage = read("../../web/src/views/Screen/planting-plan/index.vue");
        String form = read("../../web/src/views/Screen/planting-plan/components/PlanParamsStepForm.vue");
        assertTrue(controller.contains("sampling-dataset-binding"));
        assertTrue(controller.contains("sampling-dataset-bindings/summary"));
        assertTrue(planService.contains("rel.setSamplingDatasetId(datasetId)"));
        assertTrue(eligibility.contains("row.getSamplingDatasetId() == null"));
        assertTrue(eligibility.contains("row.getSamplingDatasetId(), true"));
        assertTrue(frontendApi.contains("bindSamplingDataset"));
        assertTrue(frontendPage.contains("samplingDatasetBindings"));
        assertTrue(form.contains("当前田块尚未显式绑定数据集"));
        assertTrue(form.contains("不会使用默认值或邻近田块替代"));
    }

    @Test void fieldDetailCannotMixSamplesFromHistoricalDatasets() throws Exception {
        String mapper = read("../smart-rice-business/src/main/java/com/smartrice/gis/mapper/SoilFieldMapper.java");
        assertTrue(mapper.contains("JOIN soil_field_sampling_binding binding"));
        assertTrue(mapper.contains("binding.status = 'ACTIVE'"));
        assertTrue(mapper.contains("binding.sampling_dataset_id = sn.sampling_dataset_id"));
        assertFalse(mapper.toLowerCase().contains("st_contains"));
    }

    @Test void fullAreaPaddyContractsRemainPresent() throws Exception {
        String header = read("../../web/src/Layout/screen-layout/ScreenHeader.vue");
        String layout = read("../../web/src/Layout/screen-layout/index.vue");
        String paddy = read("../../web/src/views/Screen/full-area-paddy-condition/index.vue");
        assertTrue(header.contains("class=\"dock-label header-nav-label\">全域稻情</span>"));
        assertTrue(header.contains("<DataLine />"));
        assertFalse(layout.contains("ScreenDock"));
        assertTrue(header.contains("label: '播栽方案'"));
        assertTrue(paddy.contains("getPaddyConditionYears"));
        assertFalse(paddy.contains("const years = [2024, 2025, 2026]"));
        assertTrue(paddy.contains("源栅格接入前不会请求 WMS"));
    }

    private String read(String relative) throws Exception {
        return Files.readString(Path.of(relative).normalize(), StandardCharsets.UTF_8);
    }
}
