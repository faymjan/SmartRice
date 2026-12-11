package com.smartrice.gis.web.system;

import com.smartrice.gis.service.OpsDashboardService;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class SystemHealthControllerTest {
    private static SystemHealthController controller(OpsDashboardService dashboard, String commit, boolean dirty) {
        return new SystemHealthController(dashboard, commit, dirty, "true", "server,scripts/start-backend-local-secure.ps1");
    }

    private static Map<String, Object> service(String key, String status) {
        return Map.of("key", key, "status", status);
    }

    private static List<Map<String, Object>> healthyServices() {
        return List.of(
                service("backend", "HEALTHY"),
                service("algorithm-adapter", "HEALTHY"),
                service("postgres", "HEALTHY"),
                service("redis", "HEALTHY"),
                service("minio", "HEALTHY"),
                service("geoserver", "HEALTHY"));
    }

    @Test void livenessDoesNotReadDependencies() {
        var controller = controller(mock(OpsDashboardService.class), "", true);
        assertEquals("ALIVE", controller.live().getData().get("status"));
    }

    @Test void identityRequiresExactCommitAndCleanSource() {
        var dashboard = mock(OpsDashboardService.class);
        var accepted = controller(dashboard, "a".repeat(40), false).identity();
        assertEquals(200, accepted.getStatusCode().value());
        assertEquals(true, accepted.getBody().getData().get("sourceGlobalWorktreeDirty"));
        assertEquals("server,scripts/start-backend-local-secure.ps1",
                accepted.getBody().getData().get("sourceIdentityScope"));
        assertEquals(503, controller(dashboard, "a".repeat(40), true).identity().getStatusCode().value());
        assertEquals(503, controller(dashboard, "short", false).identity().getStatusCode().value());
    }

    @Test void readinessFailsClosedForMissingOrDownRequiredDependency() {
        var dashboard = mock(OpsDashboardService.class);
        when(dashboard.getSummary(true)).thenReturn(Map.of("services", healthyServices()));
        assertEquals(200, controller(dashboard, "", true).ready().getStatusCode().value());

        when(dashboard.getSummary(true)).thenReturn(Map.of("services", List.of(service("backend", "HEALTHY"))));
        assertEquals(503, controller(dashboard, "", true).ready().getStatusCode().value());

        var down = healthyServices().stream().map(item ->
                "redis".equals(item.get("key")) ? service("redis", "DOWN") : item).toList();
        when(dashboard.getSummary(true)).thenReturn(Map.of("services", down));
        assertEquals(503, controller(dashboard, "", true).ready().getStatusCode().value());
    }
}
