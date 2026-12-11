package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateBO;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateQuery;
import com.smartrice.gis.models.vo.GrowthStageTemplateVO;
import com.smartrice.gis.service.GrowthStageTemplateService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Validated
@RestController
@RequestMapping("/business/growth-stage-template")
@SaCheckRole(UserRoleConstants.ADMIN)
public class GrowthStageTemplateController {
    @Resource
    private GrowthStageTemplateService growthStageTemplateService;

    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody GrowthStageTemplateBO bo) {
        growthStageTemplateService.createTemplate(bo);
        return Result.success();
    }

    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody GrowthStageTemplateBO bo) {
        growthStageTemplateService.updateTemplate(bo);
        return Result.success();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        growthStageTemplateService.removeById(id);
        return Result.success();
    }

    @GetMapping("/{id}")
    public Result<GrowthStageTemplateVO> getById(@PathVariable Long id) {
        GrowthStageTemplateVO vo = growthStageTemplateService.getVoById(id);
        if (vo == null) {
            return Result.error(404, "生育期模板不存在");
        }
        return Result.success(vo);
    }

    @GetMapping("/list")
    public Result<List<GrowthStageTemplateVO>> list(GrowthStageTemplateQuery query) {
        return Result.success(growthStageTemplateService.listAll(query));
    }
}
