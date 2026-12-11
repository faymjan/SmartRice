package com.smartrice.gis.web.admin;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.farm.FarmBO;
import com.smartrice.gis.models.bo.farm.FarmBoundaryUpdateBO;
import com.smartrice.gis.models.bo.farm.UserFarmAuthorizationBO;
import com.smartrice.gis.models.domain.BusiFarm;
import com.smartrice.gis.service.FarmScopeService;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.beans.BeanUtils;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;
import java.util.List;
import com.smartrice.gis.models.vo.FarmVO;

@RestController
@RequestMapping("/admin/farm-scope")
@SaCheckRole(UserRoleConstants.ADMIN)
public class FarmScopeAdminController {
    @Resource private FarmScopeService farmScopeService;

    @PostMapping("/farms")
    public Result<Long> createFarm(@Valid @RequestBody FarmBO bo) {
        BusiFarm farm = new BusiFarm();
        BeanUtils.copyProperties(bo, farm);
        return Result.success(farmScopeService.createFarm(farm, bo.getBoundaryGeojson()).getId());
    }

    @GetMapping("/farms")
    public Result<List<FarmVO>> listFarms() {
        return Result.success(farmScopeService.listAllActiveFarms());
    }

    @GetMapping("/users/{userId}/farms")
    public Result<List<Long>> listUserFarms(@PathVariable Long userId) {
        return Result.success(farmScopeService.listUserFarmIds(userId));
    }

    @GetMapping("/farms/{farmId}/boundary-impact")
    public Result<Map<String, Object>> boundaryImpact(@PathVariable Long farmId) {
        return Result.success(farmScopeService.boundaryImpact(farmId));
    }

    @PutMapping("/farms/{farmId}/boundary")
    public Result<Void> updateBoundary(@PathVariable Long farmId,
                                       @Valid @RequestBody FarmBoundaryUpdateBO bo) {
        if (!Boolean.TRUE.equals(bo.getConfirmed())) {
            return Result.error(400, "必须显式确认 Farm Boundary 变更");
        }
        farmScopeService.updateFarmBoundary(farmId, bo.getBoundaryGeojson(), bo.getExpectedBoundaryVersion());
        return Result.success();
    }

    @PutMapping("/users/{userId}/farms")
    public Result<Void> replaceUserFarms(@PathVariable Long userId,
                                         @Valid @RequestBody UserFarmAuthorizationBO bo) {
        if (!userId.equals(bo.getUserId())) {
            return Result.error(400, "path userId and body userId mismatch");
        }
        if (!Boolean.TRUE.equals(bo.getConfirmed())) {
            return Result.error(400, "必须显式确认用户农场授权变更");
        }
        farmScopeService.replaceUserFarms(userId, bo.getFarmIds());
        return Result.success();
    }
}
