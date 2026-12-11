package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

/**
 * P1-B2：旧 Prescription*Analyze 死代码须移除（无 Controller 可达；真算走 busi Facade）。
 */
class LegacyPrescriptionAnalyzeRemovedContractTest {

    @Test
    void satelliteAnalyzeServiceImpl_mustNotExist() {
        assertThrows(ClassNotFoundException.class, () ->
                Class.forName("com.smartrice.gis.service.impl.PrescriptionSatelliteAnalyzeServiceImpl"));
    }

    @Test
    void analyzeFacade_mustNotExist() {
        assertThrows(ClassNotFoundException.class, () ->
                Class.forName("com.smartrice.gis.service.impl.PrescriptionAnalyzeFacade"));
    }

    @Test
    void rgbAnalyzeServiceImpl_mustNotExist() {
        assertThrows(ClassNotFoundException.class, () ->
                Class.forName("com.smartrice.gis.service.impl.PrescriptionRgbAnalyzeServiceImpl"));
    }

    @Test
    void analyzeServiceInterface_mustNotExist() {
        assertThrows(ClassNotFoundException.class, () ->
                Class.forName("com.smartrice.gis.service.PrescriptionAnalyzeService"));
    }
}
