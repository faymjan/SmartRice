package com.smartrice.gis.web.system;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.sysConfig.SysConfigBO;
import com.smartrice.gis.models.bo.sysConfig.SysConfigQuery;
import com.smartrice.gis.models.domain.SysConfig;
import com.smartrice.gis.models.vo.SysConfigVO;
import com.smartrice.gis.service.SysConfigService;
import jakarta.annotation.Resource;
import org.springframework.util.StringUtils;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 参数配置管理接口
 */
@Validated
@RestController
@RequestMapping("/sys-config")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SysConfigController {
    @Resource
    private SysConfigService sysConfigService;

    /**
     * 新增参数配置（ADMIN）。
     */
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SysConfigBO bo) {
        sysConfigService.createConfig(bo);
        return Result.success();
    }

    /**
     * 删除参数配置（ADMIN）。
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        SysConfig entity = sysConfigService.getById(id);
        if (entity == null) {
            return Result.error(404, "sys config not found");
        }
        if (StringUtils.hasText(entity.getConfigType()) && "Y".equalsIgnoreCase(entity.getConfigType())) {
            return Result.error("系统内置参数不允许删除");
        }
        sysConfigService.removeById(id);
        return Result.success();
    }

    /**
     * 更新参数配置（ADMIN）。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SysConfigBO bo) {
        sysConfigService.updateConfig(bo);
        return Result.success();
    }

    /**
     * 根据 id 获取参数配置详情。
     */
    @GetMapping("/{id}")
    public Result<SysConfigVO> getById(@PathVariable Long id) {
        SysConfig entity = sysConfigService.getById(id);
        if (entity == null) {
            return Result.error(404, "sys config not found");
        }
        return Result.success(sysConfigService.getVO(entity));
    }

    /**
     * 参数配置列表查询（不分页）。
     */
    @GetMapping("/list")
    public Result<List<SysConfigVO>> listAll(SysConfigQuery query) {
        return Result.success(sysConfigService.listAllWithCondition(query));
    }

    /**
     * 参数配置分页查询。
     */
    @GetMapping("/page")
    public PageResult<SysConfigVO> page(SysConfigQuery query) {
        return sysConfigService.listByPage(query);
    }

    /**
     * 更新全局仿真接口token
     */
    @PutMapping("/update-simulation-api-token")
    public Result<Void> updateSimulationApiToken() {
        boolean flag = sysConfigService.updateSimulationApiToken();
        return flag ? Result.success() : Result.error("更新token失败");
    }
}
