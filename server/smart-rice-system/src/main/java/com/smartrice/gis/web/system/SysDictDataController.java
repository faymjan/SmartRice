package com.smartrice.gis.web.system;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataBO;
import com.smartrice.gis.models.bo.sysDictData.SysDictDataQuery;
import com.smartrice.gis.models.domain.SysDictData;
import com.smartrice.gis.models.vo.SysDictDataVO;
import com.smartrice.gis.service.SysDictDataService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 字典项管理接口
 */
@Validated
@RestController
@RequestMapping("/sys-dict-data")
public class SysDictDataController {
    @Resource
    private SysDictDataService sysDictDataService;

    /**
     * 新增字典数据（ADMIN）。
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SysDictDataBO bo) {
        sysDictDataService.createDictData(bo);
        return Result.success();
    }

    /**
     * 删除字典数据（ADMIN）。
     * @param id 字典数据主键 dict_code
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        sysDictDataService.removeById(id);
        return Result.success();
    }

    /**
     * 更新字典数据（ADMIN）。
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SysDictDataBO bo) {
        sysDictDataService.updateDictData(bo);
        return Result.success();
    }

    /**
     * 根据 id（dict_code）获取字典数据详情。
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @GetMapping("/{id}")
    public Result<SysDictDataVO> getById(@PathVariable Long id) {
        SysDictData entity = sysDictDataService.getById(id);
        if (entity == null) {
            return Result.error(404, "dict data not found");
        }
        return Result.success(sysDictDataService.getVO(entity));
    }

    /**
     * 字典数据列表查询（不分页）。
     * 常用筛选字段：dictType/dictLabel/status。
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @GetMapping("/list")
    public Result<List<SysDictDataVO>> listAll(SysDictDataQuery query) {
        return Result.success(sysDictDataService.listAllWithCondition(query));
    }

    /**
     * 按字典类型查询字典数据（下拉/枚举使用）。
     * 已登录业务页面需要读取；写操作与管理列表仍由 ADMIN 注解保护。
     * 仅按 dictType 查询（不附加 status 过滤）。
     */
    @GetMapping("/list-by-type/{dictType}")
    public Result<List<SysDictDataVO>> listByType(@PathVariable String dictType) {
        return Result.success(sysDictDataService.listByDictType(dictType));
    }

    /**
     * 字典数据分页查询。
     */
    @SaCheckRole(UserRoleConstants.ADMIN)
    @GetMapping("/page")
    public PageResult<SysDictDataVO> page(SysDictDataQuery query) {
        return sysDictDataService.listByPage(query);
    }
}
