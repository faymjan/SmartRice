package com.smartrice.gis.schedule;

import com.smartrice.gis.service.prescription.PrescriptionTaskMaintenanceService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Slf4j
@Component
public class PrescriptionRunningTimeoutScheduler {

    @Resource
    private PrescriptionTaskMaintenanceService prescriptionTaskMaintenanceService;

    @Scheduled(fixedDelayString = "${rice-algorithms.prescription.timeout-scan-interval-ms:60000}")
    public void scanRunningTimeouts() {
        try {
            prescriptionTaskMaintenanceService.scanRunningTimeouts();
        } catch (Exception e) {
            log.warn("operation=PRESCRIPTION_TIMEOUT_SCAN outcome=FAILED errorClass={}", e.getClass().getSimpleName());
        }
    }
}
