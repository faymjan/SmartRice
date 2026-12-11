package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.soilFieldMetricHistory.SoilFieldMetricHistoryBO;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import com.smartrice.gis.service.SoilFieldMetricHistoryService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Validated
@RestController
@RequestMapping("/business/soil-field-metric-history")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SoilFieldMetricHistoryController {
    @Resource
    private SoilFieldMetricHistoryService soilFieldMetricHistoryService;

    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SoilFieldMetricHistoryBO bo) {
        soilFieldMetricHistoryService.createHistory(bo);
        return Result.success();
    }

    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SoilFieldMetricHistoryBO bo) {
        soilFieldMetricHistoryService.updateHistory(bo);
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        soilFieldMetricHistoryService.removeById(id);
        return Result.success();
    }

    @GetMapping("/query")
    public Result<List<FieldMetricHistoryPointVO>> query(@RequestParam Long fieldId,
                                                         @RequestParam String metric,
                                                         @RequestParam(required = false) String from,
                                                         @RequestParam(required = false) String to) {
        return Result.success(soilFieldMetricHistoryService.queryHistoryPoints(fieldId, metric, from, to));
    }
}
