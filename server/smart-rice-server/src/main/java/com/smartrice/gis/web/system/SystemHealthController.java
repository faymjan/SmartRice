package com.smartrice.gis.web.system;

import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.service.OpsDashboardService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

@RestController
@RequestMapping("/health")
public class SystemHealthController {
    private static final Pattern COMMIT = Pattern.compile("[0-9a-f]{40}");
    private static final Set<String> REQUIRED = Set.of(
            "backend", "algorithm-adapter", "postgres", "redis", "minio", "geoserver");

    private final OpsDashboardService dashboard;
    private final String sourceCommit;
    private final boolean sourceDirty;
    private final String sourceGlobalDirty;
    private final String sourceScope;

    public SystemHealthController(
            OpsDashboardService dashboard,
            @Value("${SMART_RICE_SOURCE_COMMIT:}") String sourceCommit,
            @Value("${SMART_RICE_SOURCE_DIRTY:true}") boolean sourceDirty,
            @Value("${SMART_RICE_SOURCE_GLOBAL_DIRTY:unknown}") String sourceGlobalDirty,
            @Value("${SMART_RICE_SOURCE_SCOPE:}") String sourceScope) {
        this.dashboard = dashboard;
        this.sourceCommit = sourceCommit == null ? "" : sourceCommit.trim().toLowerCase();
        this.sourceDirty = sourceDirty;
        this.sourceGlobalDirty = sourceGlobalDirty == null ? "unknown" : sourceGlobalDirty.trim().toLowerCase();
        this.sourceScope = sourceScope == null ? "" : sourceScope.trim();
    }

    @GetMapping("/live")
    public Result<Map<String, Object>> live() {
        return Result.success(Map.of("ok", true, "status", "ALIVE", "serviceId", "smart-rice-backend"));
    }

    @GetMapping("/identity")
    public ResponseEntity<Result<Map<String, Object>>> identity() {
        boolean ok = COMMIT.matcher(sourceCommit).matches() && !sourceDirty;
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("ok", ok);
        data.put("serviceId", "smart-rice-backend");
        data.put("sourceCommit", sourceCommit.isBlank() ? null : sourceCommit);
        data.put("sourceWorktreeDirty", sourceDirty);
        data.put("sourceGlobalWorktreeDirty", switch (sourceGlobalDirty) {
            case "true" -> true;
            case "false" -> false;
            default -> null;
        });
        data.put("sourceIdentityScope", sourceScope.isBlank() ? null : sourceScope);
        Result<Map<String, Object>> body = ok
                ? Result.success("源码身份已验证", data)
                : new Result<>(503, "源码身份不可验证", data);
        return ResponseEntity.status(ok ? HttpStatus.OK : HttpStatus.SERVICE_UNAVAILABLE).body(body);
    }

    @GetMapping("/ready")
    public ResponseEntity<Result<Map<String, Object>>> ready() {
        Map<String, Object> summary = dashboard.getSummary(true);
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> services = (List<Map<String, Object>>) summary.getOrDefault("services", List.of());
        Map<String, String> checks = new LinkedHashMap<>();
        services.stream()
                .filter(item -> REQUIRED.contains(String.valueOf(item.get("key"))))
                .forEach(item -> checks.put(String.valueOf(item.get("key")), String.valueOf(item.get("status"))));
        boolean ok = checks.keySet().containsAll(REQUIRED)
                && REQUIRED.stream().allMatch(key -> "HEALTHY".equals(checks.get(key)));
        Map<String, Object> data = Map.of(
                "ok", ok,
                "status", ok ? "READY" : "NOT_READY",
                "checks", checks);
        Result<Map<String, Object>> body = ok
                ? Result.success("服务就绪", data)
                : new Result<>(503, "服务尚未就绪", data);
        return ResponseEntity.status(ok ? HttpStatus.OK : HttpStatus.SERVICE_UNAVAILABLE).body(body);
    }
}
