package com.smartrice.gis.web.monitor;

import cn.dev33.satoken.annotation.SaCheckRole;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.models.bo.monitor.*;
import com.smartrice.gis.service.OpsDashboardService;
import com.smartrice.gis.utils.ServerUtil;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * 系统监控接口
 */
@RestController
@RequestMapping("/monitor")
@SaCheckRole(UserRoleConstants.ADMIN)
public class MonitorController {

    private final OpsDashboardService opsDashboardService;

    public MonitorController(OpsDashboardService opsDashboardService) {
        this.opsDashboardService = opsDashboardService;
    }

    /**
     * 获取cpu信息
     */
    @GetMapping("/cpu-info")
    public ResponseEntity<CpuEntity> getCpuInfo() {
        CpuEntity cpuInfo = ServerUtil.getCpuInfo();
        return ResponseEntity.ok(cpuInfo);
    }

    /**
     * 获取内存信息
     */
    @GetMapping("/mem-info")
    public ResponseEntity<MemEntity> getMemInfo() {
        MemEntity memInfo = ServerUtil.getMemInfo();
        return ResponseEntity.ok(memInfo);
    }

    /**
     * 获取JVM信息
     */
    @GetMapping("/jvm-info")
    public ResponseEntity<JvmEntity> getJvmInfo() {
        JvmEntity jvmInfo = ServerUtil.getJvmInfo();
        return ResponseEntity.ok(jvmInfo);
    }

    /**
     * 获取系统信息
     */
    @GetMapping("/sys-info")
    public ResponseEntity<SysEntity> getSysInfo() {
        SysEntity sysInfo = ServerUtil.getSysInfo();
        return ResponseEntity.ok(sysInfo);
    }

    /**
     * 获取文件系统信息
     */
    @GetMapping("/sys-file-info")
    public ResponseEntity<List<SysFileEntity>> getSysFileInfo() {
        List<SysFileEntity> sysFileInfo = ServerUtil.getSysFileInfo();
        return ResponseEntity.ok(sysFileInfo);
    }

    /**
     * 获取所有监控信息
     */
    @GetMapping("/all-info")
    public ResponseEntity<Map<String, Object>> getSystemInfo() {
        Map<String, Object> allInfo = ServerUtil.getAllInfo();
        return ResponseEntity.ok(allInfo);
    }

    /**
     * 获取真实运维总览；所有下游探测和只读统计在服务端聚合，并缓存 30 秒。
     */
    @GetMapping("/ops-dashboard-summary")
    public ResponseEntity<Map<String, Object>> getOpsDashboardSummary(
            @RequestParam(defaultValue = "false") boolean refresh) {
        return ResponseEntity.ok(opsDashboardService.getSummary(refresh));
    }
}
