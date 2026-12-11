package com.smartrice.gis.web.system;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.LabelValue;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeBO;
import com.smartrice.gis.models.bo.sysDictType.SysDictTypeQuery;
import com.smartrice.gis.models.domain.SysDictType;
import com.smartrice.gis.models.vo.SysDictTypeVO;
import com.smartrice.gis.service.SysDictTypeService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 字典类型管理接口
 */
@Validated
@RestController
@RequestMapping("/sys-dict-type")
@SaCheckRole(UserRoleConstants.ADMIN)
public class SysDictTypeController {
    @Resource
    private SysDictTypeService sysDictTypeService;

    /**
     * 新增字典类型（ADMIN）。
     */
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody SysDictTypeBO bo) {
        sysDictTypeService.createDictType(bo);
        return Result.success();
    }

    /**
     * 删除字典类型（ADMIN）。
     * @param id 字典类型主键 dict_id
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        sysDictTypeService.removeById(id);
        return Result.success();
    }

    /**
     * 更新字典类型（ADMIN）。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody SysDictTypeBO bo) {
        sysDictTypeService.updateDictType(bo);
        return Result.success();
    }

    /**
     * 根据 id 获取字典类型详情。
     */
    @GetMapping("/{id}")
    public Result<SysDictTypeVO> getById(@PathVariable Long id) {
        SysDictType entity = sysDictTypeService.getById(id);
        if (entity == null) {
            return Result.error(404, "dict type not found");
        }
        return Result.success(sysDictTypeService.getVO(entity));
    }

    /**
     * 字典类型列表查询（不分页）。
     * 常用筛选字段：dictName/dictType。
     */
    @GetMapping("/list")
    public Result<List<SysDictTypeVO>> listAll(SysDictTypeQuery query) {
        return Result.success(sysDictTypeService.listAllWithCondition(query));
    }

    /**
     * 字典类型分页查询。
     */
    @GetMapping("/page")
    public PageResult<SysDictTypeVO> page(SysDictTypeQuery query) {
        return sysDictTypeService.listByPage(query);
    }

    /**
     * 查询下拉列表所需的字段：
     * - label: dictName
     * - value: dictType
     */
    @GetMapping("/list-id-name")
    public Result<List<LabelValue<String>>> listIdName(SysDictTypeQuery query) {
        return Result.success(sysDictTypeService.listIdNameWithCondition(query));
    }
}
