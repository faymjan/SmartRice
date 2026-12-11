package com.smartrice.gis.schedule;

import com.smartrice.gis.config.CultivationAlgorithmConfig;
import com.smartrice.gis.mapper.PlantingPlanMapper;
import com.smartrice.gis.service.PlantingPlanAnalyzeService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Advances persisted cultivation batches independently of browser polling. */
@Slf4j
@Component
public class CultivationBatchProgressScheduler {

    @Resource private PlantingPlanMapper plantingPlanMapper;
    @Resource private PlantingPlanAnalyzeService plantingPlanAnalyzeService;
    @Resource private CultivationAlgorithmConfig cultivationAlgorithmConfig;
    @Value("${rust-fs.client.bucket-name}@${rust-fs.client.endpoint}") private String storageNamespace;

    @Scheduled(fixedDelayString = "${rice-algorithms.cultivation.batch-scan-interval-ms:2000}")
    public void advanceRunningBatches() {
        int limit = Math.max(1, Math.min(cultivationAlgorithmConfig.getBatchScanLimit(), 100));
        for (Long planId : plantingPlanMapper.selectRunningCultivationPlanIds(storageNamespace, limit)) {
            try {
                plantingPlanAnalyzeService.syncProgressInternal(planId);
            } catch (Exception e) {
                log.warn("operation=CULTIVATION_PARENT_PROGRESS outcome=FAILED planId={} errorClass={}",
                        planId, e.getClass().getSimpleName());
            }
        }
    }
}
