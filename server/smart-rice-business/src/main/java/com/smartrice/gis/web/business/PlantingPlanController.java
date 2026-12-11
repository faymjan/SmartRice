package com.smartrice.gis.web.business;

import cn.dev33.satoken.stp.StpUtil;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.PresignedUrlResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PolygonFieldQuery;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanBO;
import com.smartrice.gis.models.bo.plantingPlan.PlantingPlanQuery;
import com.smartrice.gis.models.vo.PlantingPlanAnalyzeVO;
import com.smartrice.gis.models.vo.PlantingPlanVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.service.PlantingPlanAnalyzeService;
import com.smartrice.gis.service.PlantingPlanService;
import com.smartrice.gis.service.CultivationSoilEligibilityService;
import com.smartrice.gis.service.CultivationBatchPreflightService;
import com.smartrice.gis.models.bo.cultivation.CultivationBatchPreflightBO;
import com.smartrice.gis.models.vo.CultivationBatchPreflightVO;
import com.smartrice.gis.models.bo.cultivation.SoilDatasetBindingBO;
import com.smartrice.gis.models.bo.cultivation.SoilDatasetBindingSummaryBO;
import com.smartrice.gis.models.vo.SamplingDatasetVO;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import jakarta.validation.Valid;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 种植规划方案接口
 */
@Slf4j
@Validated
@RestController
@RequestMapping("/business/planting-plan")
public class PlantingPlanController {

    @Resource
    private PlantingPlanService plantingPlanService;

    @Resource
    private PlantingPlanAnalyzeService plantingPlanAnalyzeService;

    @Resource
    private CultivationSoilEligibilityService cultivationSoilEligibilityService;
    @Resource private CultivationBatchPreflightService cultivationBatchPreflightService;
    @Resource private SamplingDatasetService samplingDatasetService;
    @Resource private SoilDatasetBindingService soilDatasetBindingService;

    @PostMapping
    public Result<Long> create(@Validated(CreateGroup.class) @RequestBody PlantingPlanBO bo) {
        Long planId = plantingPlanService.createPlantingPlan(bo);
        if (Boolean.TRUE.equals(bo.getAutoExecute())) {
            plantingPlanAnalyzeService.submitAnalyze(planId);
            log.info("种植方案已保存并提交分析, planId={}", planId);
        }
        return Result.success(planId);
    }

    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody PlantingPlanBO bo) {
        plantingPlanService.updatePlantingPlan(bo);
        if (Boolean.TRUE.equals(bo.getAutoExecute())) {
            plantingPlanAnalyzeService.submitAnalyze(bo.getId());
            log.info("种植方案已更新并提交分析, planId={}", bo.getId());
        }
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        plantingPlanService.deletePlantingPlan(id);
        return Result.success();
    }

    @GetMapping("/{id}")
    public Result<PlantingPlanVO> getById(@PathVariable Long id) {
        PlantingPlanVO detail = plantingPlanService.getDetailById(id);
        if (detail == null) {
            return Result.error(404, "种植方案不存在");
        }
        return Result.success(detail);
    }

    @GetMapping("/page")
    public PageResult<PlantingPlanVO> page(PlantingPlanQuery query) {
        if (Boolean.TRUE.equals(query.getIncludeTestOnly()) && !StpUtil.hasRole(UserRoleConstants.ADMIN)) {
            throw new BusinessException(403, "includeTestOnly requires ADMIN");
        }
        return plantingPlanService.listByPage(query);
    }

    @PostMapping("/fields/query-by-bbox")
    public Result<List<ScreenSoilFieldVO>> queryFieldsByBbox(@Valid @RequestBody BboxFieldQuery query) {
        return Result.success(plantingPlanService.queryFieldsByBbox(query));
    }

    @PostMapping("/fields/query-by-polygon")
    public Result<List<ScreenSoilFieldVO>> queryFieldsByPolygon(@Valid @RequestBody PolygonFieldQuery query) {
        return Result.success(plantingPlanService.queryFieldsByPolygon(query));
    }

    @GetMapping("/fields/{fieldId}/soil-eligibility")
    public Result<CultivationSoilEligibilityVO> soilEligibility(@PathVariable Long fieldId) {
        return Result.success(cultivationSoilEligibilityService.evaluate(fieldId, false));
    }

    @GetMapping("/fields/{fieldId}/sampling-datasets")
    public Result<List<SamplingDatasetVO>> samplingDatasets(@PathVariable Long fieldId) {
        return Result.success(samplingDatasetService.listAvailable(fieldId).stream()
                .map(samplingDatasetService::toVo).toList());
    }

    @GetMapping("/sampling-datasets")
    public Result<List<SamplingDatasetVO>> samplingDatasetsByFarm(@RequestParam Long farmId) {
        return Result.success(samplingDatasetService.listAvailableForFarm(farmId));
    }

    @GetMapping("/sampling-datasets/{datasetId}")
    public Result<SamplingDatasetVO> samplingDatasetDetail(@PathVariable Long datasetId) {
        return Result.success(samplingDatasetService.detail(datasetId));
    }

    @GetMapping("/fields/{fieldId}/sampling-dataset-binding")
    public Result<SoilDatasetBindingVO> currentSamplingDatasetBinding(@PathVariable Long fieldId) {
        return Result.success(soilDatasetBindingService.current(fieldId));
    }

    @PutMapping("/fields/{fieldId}/sampling-dataset-binding")
    public Result<SoilDatasetBindingVO> bindSamplingDataset(@PathVariable Long fieldId,
                                                             @RequestBody SoilDatasetBindingBO request) {
        return Result.success(soilDatasetBindingService.bind(fieldId, request));
    }

    @DeleteMapping("/fields/{fieldId}/sampling-dataset-binding")
    public Result<Void> unbindSamplingDataset(@PathVariable Long fieldId) {
        soilDatasetBindingService.unbind(fieldId);
        return Result.success();
    }

    @PostMapping("/sampling-dataset-bindings/summary")
    public Result<List<SoilDatasetBindingVO>> samplingDatasetBindingSummary(
            @RequestBody SoilDatasetBindingSummaryBO request) {
        return Result.success(soilDatasetBindingService.summary(request.getFarmId(), request.getFieldIds()));
    }

    @PostMapping("/batch/preflight")
    public Result<CultivationBatchPreflightVO> batchPreflight(@RequestBody CultivationBatchPreflightBO request) {
        return Result.success(cultivationBatchPreflightService.preflight(request));
    }

    @PostMapping("/{id}/analyze")
    public Result<PlantingPlanAnalyzeVO> analyze(@PathVariable Long id) {
        return Result.success(plantingPlanAnalyzeService.submitAnalyze(id));
    }

    @GetMapping("/{id}/progress")
    public Result<PlantingPlanVO> progress(@PathVariable Long id) {
        return Result.success(plantingPlanAnalyzeService.syncProgress(id));
    }

    @GetMapping("/{id}/download/pdf-url")
    public Result<PresignedUrlResult> downloadPdfUrl(@PathVariable Long id) {
        return Result.success(plantingPlanAnalyzeService.getPdfPresignedUrl(id));
    }

    @GetMapping("/{id}/download/pdf")
    public ResponseEntity<byte[]> downloadPdf(@PathVariable Long id) {
        byte[] bytes = plantingPlanAnalyzeService.downloadPdf(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"planting-plan-" + id + ".pdf\"")
                .contentType(MediaType.APPLICATION_PDF)
                .body(bytes);
    }

    @GetMapping("/{id}/download/json")
    public Result<Map<String, Object>> downloadJson(@PathVariable Long id) {
        return Result.success(plantingPlanAnalyzeService.downloadJson(id));
    }
}
