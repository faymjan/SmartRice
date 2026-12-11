package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.soilFieldProfile.SoilFieldProfileBO;
import com.smartrice.gis.models.vo.SoilFieldProfileVO;
import com.smartrice.gis.service.SoilFieldProfileService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Validated
@RestController
@RequestMapping("/business/soil-field-profile")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SoilFieldProfileController {
    @Resource
    private SoilFieldProfileService soilFieldProfileService;

    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SoilFieldProfileBO bo) {
        soilFieldProfileService.createProfile(bo);
        return Result.success();
    }

    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SoilFieldProfileBO bo) {
        soilFieldProfileService.updateProfile(bo);
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        soilFieldProfileService.removeById(id);
        return Result.success();
    }

    @GetMapping("/{id}")
    public Result<SoilFieldProfileVO> getById(@PathVariable Long id) {
        SoilFieldProfileVO vo = soilFieldProfileService.getVoById(id);
        if (vo == null) {
            return Result.error(404, "展示档案不存在");
        }
        return Result.success(vo);
    }

    @GetMapping("/list")
    public Result<List<SoilFieldProfileVO>> listByField(@RequestParam Long fieldId) {
        return Result.success(soilFieldProfileService.listByFieldId(fieldId));
    }
}
