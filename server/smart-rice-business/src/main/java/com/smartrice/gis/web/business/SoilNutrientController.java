package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientQuery;
import com.smartrice.gis.models.domain.TbSoilNutrient;
import com.smartrice.gis.models.vo.SoilNutrientVO;
import com.smartrice.gis.service.SoilNutrientService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 土壤养分管理接口
 */
@Validated
@RestController
@RequestMapping("/business/soil-nutrient")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SoilNutrientController {
    @Resource
    private SoilNutrientService soilNutrientService;

    /**
     * 新增土壤养分记录（ADMIN）。
     */
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SoilNutrientBO bo) {
        soilNutrientService.createSoilNutrient(bo);
        return Result.success();
    }

    /** Import or a clearly delimited manual group. Creates one field-bound dataset atomically. */
    @PostMapping("/sampling-datasets/{fieldId}/points")
    public Result<Long> createDataset(@PathVariable Long fieldId, @RequestBody List<SoilNutrientBO> points) {
        return Result.success(soilNutrientService.createSamplingDataset(fieldId, points));
    }

    /**
     * 删除土壤养分记录（ADMIN）。
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        soilNutrientService.removeById(id);
        return Result.success();
    }

    /**
     * 更新土壤养分记录（ADMIN）。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SoilNutrientBO bo) {
        soilNutrientService.updateSoilNutrient(bo);
        return Result.success();
    }

    /**
     * 根据 id 获取土壤养分详情。
     */
    @GetMapping("/{id}")
    public Result<SoilNutrientVO> getById(@PathVariable Long id) {
        TbSoilNutrient entity = soilNutrientService.getById(id);
        if (entity == null) {
            return Result.error(404, "soil nutrient not found");
        }
        return Result.success(soilNutrientService.getVO(entity));
    }

    /**
     * 土壤养分列表查询（不分页）。
     */
    @GetMapping("/list")
    public Result<List<SoilNutrientVO>> listAll(SoilNutrientQuery query) {
        return Result.success(soilNutrientService.listAllWithCondition(query));
    }

    /**
     * 土壤养分分页查询。
     */
    @GetMapping("/page")
    public PageResult<SoilNutrientVO> page(SoilNutrientQuery query) {
        return soilNutrientService.listByPage(query);
    }
}
