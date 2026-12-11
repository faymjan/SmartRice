package com.smartrice.gis.service;

import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;

public interface ToolEligibilityService {
    void requireTaskEligible(BusiPrescriptionTask task);
    void revalidateForResult(BusiPrescriptionTask task);
}
