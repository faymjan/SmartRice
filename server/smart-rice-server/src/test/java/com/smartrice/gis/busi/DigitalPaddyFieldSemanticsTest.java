package com.smartrice.gis.busi;

import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.models.vo.FieldStatisticVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.impl.ScreenServiceImpl;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DigitalPaddyFieldSemanticsTest {
    @Test
    void statisticSeparatesBusinessTotalFromMapLocatableFields() throws Exception {
        SoilFieldMapper mapper = mock(SoilFieldMapper.class);
        FarmScopeService farmScopeService = mock(FarmScopeService.class);
        when(farmScopeService.requireActiveFarm(null)).thenReturn(9L);
        when(mapper.selectCount(any())).thenReturn(115L);
        when(mapper.countLocatableFields(9L)).thenReturn(104L);
        when(mapper.countFieldsWithBusinessArea(9L)).thenReturn(115L);
        when(mapper.getSoilFieldSumArea(9L)).thenReturn(6_914_265.3067151143D);

        ScreenServiceImpl service = new ScreenServiceImpl();
        inject(service, "soilFieldMapper", mapper);
        inject(service, "farmScopeService", farmScopeService);

        FieldStatisticVO statistic = service.queryFieldStatisticData();

        assertEquals(115L, statistic.getTotal());
        assertEquals(104L, statistic.getLocatableTotal());
        assertEquals(11L, statistic.getSpatialIssueTotal());
        assertEquals(115L, statistic.getAreaScopeCount());
        assertEquals("BUSINESS_FIELD_AREA", statistic.getAreaSource());
        assertEquals("总面积", statistic.getAreaLabel());
        assertEquals(6_914_265.3067151143D, statistic.getTotalArea(), 0.000001D);
    }

    @Test
    void mapperAnnotationsParseWithActualMyBatisLanguageDriver() {
        var driver = new org.apache.ibatis.scripting.xmltags.XMLLanguageDriver();
        var configuration = new org.apache.ibatis.session.Configuration();
        for (var type : java.util.List.of(com.smartrice.gis.mapper.SoilFieldMapper.class,
                com.smartrice.gis.mapper.PlantingPlanMapper.class, com.smartrice.gis.mapper.PrescriptionTaskMapper.class)) {
            for (var method : type.getDeclaredMethods()) {
                var select = method.getAnnotation(org.apache.ibatis.annotations.Select.class);
                if (select != null) assertDoesNotThrow(() -> driver.createSqlSource(configuration,
                        String.join(" ", select.value()), java.util.Map.class), method.getName());
            }
        }
    }

    @Test
    void businessListAndMapListUseIndependentEligibilityGates() throws Exception {
        String service = read(Path.of("..", "smart-rice-business", "src", "main", "java",
                "com", "smartrice", "gis", "service", "impl", "SoilFieldServiceImpl.java"));
        String mapper = read(Path.of("..", "smart-rice-business", "src", "main", "java",
                "com", "smartrice", "gis", "mapper", "SoilFieldMapper.java"));
        String map = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout",
                "ScreenMainContent.vue"));
        String regionPanel = read(Path.of("..", "..", "web", "src", "views", "Screen",
                "digital-paddy", "RegionInfoPanel.vue"));

        assertFalse(service.contains("wrapper.eq(TbSoilField::getScopeStatus, \"VALID\")"));
        assertTrue(mapper.contains("AND ST_IsValid(geom)"));
        assertTrue(mapper.contains("AND ST_SRID(geom) = 4326"));
        assertTrue(map.contains("fitInitialDigitalPaddyFieldView"));
        assertTrue(map.contains("不代表长江农场权威边界"));
        assertTrue(regionPanel.contains("SQUARE_METERS_PER_MU = 666.6666667"));
        assertTrue(regionPanel.contains("<span class=\"summary-label\">总面积</span>"));
        assertTrue(regionPanel.contains("{{ formattedAreaMu }}<small>亩</small>"));
        assertFalse(regionPanel.contains("{{ fieldStatistic.areaLabel }}（m²）"));
    }

    @Test
    void mapFieldListCacheKeyIsVersionedForEligibilityContract() throws Exception {
        ScreenServiceImpl service = new ScreenServiceImpl();
        assertTrue(service.buildFieldListCacheKey(null).startsWith("v3|"));
    }

    @Test
    void initialFieldFlightUsesTrueGlobeRotationOnceAndKeepsReducedMotionSafeArea() throws Exception {
        String map = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout",
                "ScreenMainContent.vue"));

        assertTrue(map.contains("const DIGITAL_PADDY_FLIGHT_DURATION_SECONDS = 4.0"));
        assertTrue(map.contains("viewer.scene.globe.tilesLoaded"));
        assertTrue(map.contains("isDigitalPaddyRoute() && !viewer.isDestroyed()"));
        assertTrue(map.contains("!isDigitalPaddyRoute() || viewer.isDestroyed()"));
        assertTrue(map.contains("Invalidate every pending intro/fit continuation before Viewer teardown"));
        assertTrue(map.contains("initialFarmFlyCompleted || initialFarmFlyInProgress"));
        assertTrue(map.contains("initialFarmFlyCompleted = true"));
        assertTrue(map.contains("prefers-reduced-motion: reduce"));
        assertTrue(map.contains("initialFieldFitState.value = 'REDUCED'"));
        assertTrue(map.contains("const DIGITAL_PADDY_GLOBE_INTRO_LONGITUDE = 35"));
        assertTrue(map.contains("const DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS = 15_000_000"));
        assertTrue(map.contains(":data-intro-camera-mode=\"'TRUE_GLOBE'\""));
        assertTrue(map.contains("maximumHeight: DIGITAL_PADDY_GLOBE_INTRO_HEIGHT_METERS"));
        assertTrue(map.contains("easingFunction: EasingFunction.CUBIC_OUT"));
        assertTrue(map.contains("createDigitalPaddySafeAreaDestination"));
        assertTrue(map.contains("SCREEN_SIDE_PANEL_WIDTH + 28"));
        assertTrue(map.contains("const destination = createDigitalPaddySafeAreaDestination(viewer, locatableFieldBounds)"));
        assertTrue(map.contains("viewer.camera.setView({ destination })"));
    }

    @Test
    void headerMovesOnlySideGroupsWithinTheExistingSafeArea() throws Exception {
        String header = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout",
                "ScreenHeader.vue"));

        assertTrue(header.contains("transform: translateY(4px)"));
        // Accepted header baseline includes the local 11px visual adjustment.
        assertTrue(java.util.regex.Pattern.compile("transform: translateY\\((10(?:\\.5)?|11)px\\)").matcher(header).find());
        assertFalse(header.contains("光明农场"));
    }

    @Test
    void fieldClickPopupIsAboveRouteOverlayAndViewportSafe() throws Exception {
        String map = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout",
                "ScreenMainContent.vue"));
        String popup = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout",
                "SoilFieldMapPopup.vue"));

        assertTrue(map.contains("onEntityClick: ({ id, entity }) =>"));
        assertTrue(map.contains("popupVisible.value = true"));
        assertTrue(popup.contains("data-testid=\"soil-field-map-popup\""));
        assertTrue(popup.contains("role=\"dialog\""));
        assertTrue(popup.contains("z-index: 1300"));
        assertTrue(popup.contains("width: min(400px, calc(100vw - 24px))"));
        assertTrue(popup.contains("max-height: calc(100vh - 24px)"));
        assertTrue(popup.contains("prefers-reduced-motion: reduce"));
        assertTrue(popup.contains("aria-label=\"关闭田块信息\""));
        assertTrue(popup.contains("田块 {{ fieldDisplayNumber(detail) }}"));
        assertFalse(popup.contains("<span class=\"item-label\">序号</span>"));
        assertTrue(read(Path.of("..", "..", "web", "src", "utils", "field-display.ts"))
                .contains("replace(/^0+(?=\\d)/, '')"));
    }

    @Test
    void splitLauncherKeepsNormalAndQaRedisNamespacesDistinct() throws Exception {
        String launcher = read(Path.of("..", "..", "SMART_RICE_START_LOCAL_SECURE.ps1"));

        assertTrue(launcher.contains("$authRedisDatabase = if ($BackendPort -eq 12653) { '11' } else { '12' }"));
        assertTrue(launcher.contains("SetEnvironmentVariable('SPRING_DATA_REDIS_DATABASE', $authRedisDatabase"));
        assertTrue(launcher.contains("'SPRING_DATA_REDIS_DATABASE'"));
    }

    @Test
    void localSecretStoreIsDurableFailClosedAndExcludedFromRuntimeCleanup() throws Exception {
        String store = read(Path.of("..", "..", "scripts", "local-secret-store.ps1"));
        String launcher = read(Path.of("..", "..", "SMART_RICE_START_LOCAL_SECURE.ps1"));
        String cleanup = read(Path.of("..", "..", "scripts", "cleanup-test-only-data.ps1"));
        String geoserver = read(Path.of("..", "..", "scripts", "start-geoserver-local.ps1"));

        assertTrue(store.contains("SMART_RICE_LOCAL_SECRET_DIR"));
        assertTrue(store.contains("Join-Path $env:LOCALAPPDATA 'SmartRice\\secrets'"));
        assertTrue(store.contains("Local secret store must be outside the project and .runtime."));
        assertTrue(store.contains("Required local secret is missing: $Alias"));
        assertTrue(store.contains("legacy location is a one-way migration input"));
        assertFalse(store.contains("Remove-Item"));
        assertTrue(launcher.contains("Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists"));
        assertTrue(cleanup.contains("Import-SmartRiceLocalSecret -ProjectRoot $Root"));
        assertFalse(cleanup.contains(".runtime\\local-secrets"));
        assertTrue(geoserver.contains("Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists"));
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }

    private static String read(Path path) throws Exception {
        return Files.readString(path.normalize(), StandardCharsets.UTF_8);
    }
}
