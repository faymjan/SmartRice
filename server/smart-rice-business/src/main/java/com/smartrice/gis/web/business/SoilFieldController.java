package com.smartrice.gis.web.business;

import cn.dev33.satoken.stp.StpUtil;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.bo.soilField.SoilFieldBO;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.vo.SoilFieldVO;
import com.smartrice.gis.service.SoilFieldService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Optional;

/**
 * 作物地块管理接口
 */
@Validated
@RestController
@RequestMapping("/business/soil-field")
public class SoilFieldController {
    @Resource
    private SoilFieldService soilFieldService;

    /**
     * 新增作物地块。
     */
    @PostMapping
    public Result<Long> create(@Validated(CreateGroup.class) @RequestBody SoilFieldBO bo) {
        Long id = soilFieldService.createSoilField(bo);
        return Result.success(id);
    }

    /**
     * 删除作物地块。
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        soilFieldService.removeById(id);
        return Result.success();
    }

    /**
     * 更新作物地块。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SoilFieldBO bo) {
        soilFieldService.updateSoilField(bo);
        return Result.success();
    }

    /**
     * 根据 id 获取作物地块详情。
     */
    @GetMapping("/{id}")
    public Result<SoilFieldVO> getById(@PathVariable Long id,
                                       @RequestParam(value = "withNutrient",defaultValue = "false")Boolean withNutrient) {
        SoilFieldVO detail = soilFieldService.getDetailById(id,withNutrient);
        if (detail == null) {
            return Result.error(404, "soil field not found");
        }
        return Result.success(detail);
    }

    /**
     * 作物地块列表查询（不分页）。
     */
    @GetMapping("/list")
    public Result<List<SoilFieldVO>> listAll(SoilFieldQuery query) {
        requireAdminForTestData(query);
        return Result.success(soilFieldService.listAllWithCondition(query));
    }

    /**
     * 作物地块分页查询。
     */
    @GetMapping("/page")
    public PageResult<SoilFieldVO> page(SoilFieldQuery query) {
        requireAdminForTestData(query);
        return soilFieldService.listByPage(query);
    }

    private void requireAdminForTestData(SoilFieldQuery query) {
        if (Boolean.TRUE.equals(query.getIncludeTestOnly()) && !StpUtil.hasRole(UserRoleConstants.ADMIN)) {
            throw new BusinessException(403, "includeTestOnly requires ADMIN");
        }
    }
}
