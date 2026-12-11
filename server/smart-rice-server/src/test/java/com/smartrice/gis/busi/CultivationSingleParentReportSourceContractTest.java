package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class CultivationSingleParentReportSourceContractTest {

    @Test
    void childLifecycleDoesNotDownloadOrUploadFieldPdf() throws Exception {
        String source = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/service/impl/PlantingPlanAnalyzeServiceImpl.java"));
        assertFalse(source.contains("/fields/\" + field.get(\"fieldId\") + \"/result_plan.pdf"));
        assertFalse(source.contains("resolveResultSummary(data, reportId, result)"));
        assertTrue(source.contains("postBytes(\"/report/parent/pdf\""));
        assertTrue(source.contains("PDF_OBJECT_KEY_TEMPLATE"));
    }

    @Test
    void frontendPollingIsRecursiveAbortableAndNotIntervalBased() throws Exception {
        String source = Files.readString(Path.of("../../web/src/views/Screen/planting-plan/index.vue"));
        assertFalse(source.contains("setInterval(tick, 2000)"));
        assertTrue(source.contains("new AbortController()"));
        assertTrue(source.contains("setTimeout(() => void tick(), 2000)"));
        assertFalse(source.contains("请选择田块后查看或下载该田块报告"));
    }

    @Test
    void userFacingPdfApiHasOnlyParentIdentity() throws Exception {
        String controller = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/web/business/PlantingPlanController.java"));
        String frontend = Files.readString(Path.of("../../web/src/api/business/planting-plan/index.ts"));
        assertFalse(controller.contains("downloadPdfUrl(@PathVariable Long id, @RequestParam"));
        assertFalse(controller.contains("downloadPdf(@PathVariable Long id, @RequestParam"));
        assertFalse(frontend.contains("downloadPlantingPlanPdf = (id: number | string, fieldId?: string)"));
        assertFalse(frontend.contains("params: { fieldId }"));
    }

    @Test
    void backendSchedulerAdvancesPersistedRunningParentsWithoutBrowserPolling() throws Exception {
        String scheduler = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/schedule/CultivationBatchProgressScheduler.java"));
        String mapper = Files.readString(Path.of("../smart-rice-business/src/main/java/com/smartrice/gis/mapper/PlantingPlanMapper.java"));
        assertTrue(scheduler.contains("syncProgressInternal(planId)"));
        assertTrue(mapper.contains("WHERE status = 'running'"));
        assertTrue(mapper.contains("execution_storage_namespace = #{storageNamespace}"));
        assertTrue(mapper.contains("LIMIT #{limit}"));
    }
}
