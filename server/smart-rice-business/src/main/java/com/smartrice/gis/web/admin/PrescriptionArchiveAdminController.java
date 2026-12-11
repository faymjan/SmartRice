package com.smartrice.gis.web.admin;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.domain.TbPrescriptionArchiveTask;
import com.smartrice.gis.service.PrescriptionArchiveTaskService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 处方异步归档运维接口（失败重试 / 取消 / 查询）。
 */
@Slf4j
@RestController
@RequestMapping("/admin/prescription-archive")
@SaCheckRole(UserRoleConstants.ADMIN)
public class PrescriptionArchiveAdminController {

    @Resource
    private PrescriptionArchiveTaskService prescriptionArchiveTaskService;

    @GetMapping("/page")
    public PageResult<TbPrescriptionArchiveTask> page(
            @RequestParam(value = "pageNum", required = false) Integer pageNum,
            @RequestParam(value = "pageSize", required = false) Integer pageSize,
            @RequestParam(value = "prescriptionTaskId", required = false) Long prescriptionTaskId,
            @RequestParam(value = "archiveType", required = false) String archiveType,
            @RequestParam(value = "status", required = false) String status) {
        return prescriptionArchiveTaskService.page(pageNum, pageSize, prescriptionTaskId, archiveType, status);
    }

    @PostMapping("/{id}/retry")
    public Result<TbPrescriptionArchiveTask> retry(@PathVariable Long id) {
        return Result.success(prescriptionArchiveTaskService.retry(id));
    }

    @PostMapping("/{id}/cancel")
    public Result<Void> cancel(@PathVariable Long id) {
        prescriptionArchiveTaskService.cancel(id);
        return Result.success();
    }

    @GetMapping("/task/{taskId}/summary")
    public Result<Map<String, Object>> summary(@PathVariable Long taskId) {
        return Result.success(prescriptionArchiveTaskService.summary(taskId));
    }
}
