package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.soilFieldFarmingRecord.SoilFieldFarmingRecordBO;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;
import com.smartrice.gis.service.SoilFieldFarmingRecordService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Validated
@RestController
@RequestMapping("/business/soil-field-farming-record")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SoilFieldFarmingRecordController {
    @Resource
    private SoilFieldFarmingRecordService soilFieldFarmingRecordService;

    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SoilFieldFarmingRecordBO bo) {
        soilFieldFarmingRecordService.createRecord(bo);
        return Result.success();
    }

    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SoilFieldFarmingRecordBO bo) {
        soilFieldFarmingRecordService.updateRecord(bo);
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        soilFieldFarmingRecordService.removeById(id);
        return Result.success();
    }

    @GetMapping("/{id}")
    public Result<SoilFieldFarmingRecordVO> getById(@PathVariable Long id) {
        SoilFieldFarmingRecordVO vo = soilFieldFarmingRecordService.getVoById(id);
        if (vo == null) {
            return Result.error(404, "农事记录不存在");
        }
        return Result.success(vo);
    }

    @GetMapping("/list")
    public Result<List<SoilFieldFarmingRecordVO>> listByField(@RequestParam Long fieldId) {
        return Result.success(soilFieldFarmingRecordService.listByFieldId(fieldId));
    }
}
