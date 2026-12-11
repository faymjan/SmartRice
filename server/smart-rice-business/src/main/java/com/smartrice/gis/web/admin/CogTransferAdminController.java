package com.smartrice.gis.web.admin;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.vo.CogTransferTaskVO;
import com.smartrice.gis.service.CogTransferTaskService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * COG 转换运维（T1：台账来自 busi.cog_transfer；路径 id = 处方任务 ID）。
 */
@Slf4j
@RestController
@RequestMapping("/admin/cog-transfer")
@SaCheckRole(UserRoleConstants.ADMIN)
public class CogTransferAdminController {

    @Resource
    private CogTransferTaskService cogTransferTaskService;

    @GetMapping("/page")
    public PageResult<CogTransferTaskVO> page(
            @RequestParam(value = "pageNum", required = false) Integer pageNum,
            @RequestParam(value = "pageSize", required = false) Integer pageSize,
            @RequestParam(value = "prescriptionTaskId", required = false) Long prescriptionTaskId,
            @RequestParam(value = "status", required = false) String status) {
        return cogTransferTaskService.page(pageNum, pageSize, prescriptionTaskId, status);
    }

    /** @param id 处方任务雪花 ID（与 busi 任务 id 一致） */
    @PostMapping("/{id}/retry")
    public Result<CogTransferTaskVO> retry(@PathVariable Long id) {
        return Result.success(cogTransferTaskService.retry(id));
    }
}
