package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.farm.FarmAoiScopeBO;
import com.smartrice.gis.models.domain.BusiFarm;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.vo.FarmVO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;

import java.util.List;
import java.util.Map;

public interface FarmScopeService {
    Long currentUserId();
    List<FarmVO> listAuthorizedFarms();
    List<FarmVO> listAllActiveFarms();
    List<Long> listUserFarmIds(Long userId);
    FarmVO requireAuthorizedFarm(Long farmId);
    Long requireActiveFarm(Long explicitFarmId);
    void requireFieldAccess(Long farmId, Long fieldId);
    Long requireFieldFarm(Long fieldId);
    Long requireFarmLinkedField(Long fieldId);
    Long requireTaskAccess(Long taskId);
    void requireTaskAccess(Long taskId, Long farmId);
    Long requirePlantingPlanAccess(Long planId);
    void requirePlantingPlanSpatialEligibility(TbPlantingPlan plan);
    void requireTaskSpatialEligibility(BusiPrescriptionTask task);
    void revalidateTaskScopeForResult(BusiPrescriptionTask task);
    SpatialScopeResultVO classifyAoi(FarmAoiScopeBO bo);
    String requireWithinOrExplicitClip(Long farmId, String geojson, boolean clipConfirmed);
    String boundaryHash(Long farmId);
    Long boundaryVersion(Long farmId);
    BusiFarm createFarm(BusiFarm farm, String boundaryGeojson);
    Map<String, Object> boundaryImpact(Long farmId);
    void updateFarmBoundary(Long farmId, String boundaryGeojson, Long expectedBoundaryVersion);
    void replaceUserFarms(Long userId, List<Long> farmIds);
}
