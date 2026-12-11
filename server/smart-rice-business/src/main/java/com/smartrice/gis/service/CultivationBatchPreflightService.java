package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.cultivation.CultivationBatchPreflightBO;
import com.smartrice.gis.models.vo.CultivationBatchPreflightVO;

public interface CultivationBatchPreflightService {
    CultivationBatchPreflightVO preflight(CultivationBatchPreflightBO request);
}
