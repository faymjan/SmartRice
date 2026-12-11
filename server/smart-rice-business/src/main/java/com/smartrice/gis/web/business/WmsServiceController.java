package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.wmsService.WmsServiceBO;
import com.smartrice.gis.models.bo.wmsService.WmsServiceQuery;
import com.smartrice.gis.models.domain.TbWmsService;
import com.smartrice.gis.models.vo.WmsServiceVO;
import com.smartrice.gis.service.WmsServiceService;
import jakarta.annotation.Resource;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * WMS 服务管理接口
 */
@Validated
@RestController
@RequestMapping("/business/wms-service")
@SaCheckRole(UserRoleConstants.ADMIN)
public class WmsServiceController {
    @Resource
    private WmsServiceService wmsServiceService;

    /**
     * 新增 WMS 服务（ADMIN）。
     */
    @PostMapping
    public Result<Void> create(@Validated(CreateGroup.class) @RequestBody WmsServiceBO bo) {
        wmsServiceService.createWmsService(bo);
        return Result.success();
    }

    /**
     * 删除 WMS 服务（ADMIN）。
     */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        wmsServiceService.removeById(id);
        return Result.success();
    }

    /**
     * 更新 WMS 服务（ADMIN）。
     */
    @PutMapping
    public Result<Void> update(@Validated(UpdateGroup.class) @RequestBody WmsServiceBO bo) {
        wmsServiceService.updateWmsService(bo);
        return Result.success();
    }

    /**
     * 根据 id 获取 WMS 服务详情。
     */
    @GetMapping("/{id}")
    public Result<WmsServiceVO> getById(@PathVariable Long id) {
        TbWmsService entity = wmsServiceService.getById(id);
        if (entity == null) {
            return Result.error(404, "wms service not found");
        }
        return Result.success(wmsServiceService.getVO(entity));
    }

    /**
     * WMS 服务列表查询（不分页）。
     */
    @GetMapping("/list")
    public Result<List<WmsServiceVO>> listAll(WmsServiceQuery query) {
        return Result.success(wmsServiceService.listAllWithCondition(query));
    }

    /**
     * WMS 服务分页查询。
     */
    @GetMapping("/page")
    public PageResult<WmsServiceVO> page(WmsServiceQuery query) {
        return wmsServiceService.listByPage(query);
    }
}
