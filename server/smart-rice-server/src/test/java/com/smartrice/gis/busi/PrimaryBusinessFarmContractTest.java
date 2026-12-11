package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PrimaryBusinessFarmContractTest {
    @Test
    void primaryFarmSeedKeepsIdentitySeparateFromBoundary() throws Exception {
        String sql = read(Path.of("..", "SQL", "phase_pr20_primary_business_farm.sql"));

        assertTrue(sql.contains("'GUANGMING_CHONGMING'"));
        assertTrue(sql.contains("'长江农场'"));
        assertTrue(sql.contains("'上海市崇明区'"));
        assertTrue(sql.contains("'OWNER_CONFIRMED_PROJECT_CONTEXT'"));
        assertTrue(sql.replace("\r\n", "\n").contains("NULL,\n  'UNRESOLVED'"));
        assertFalse(sql.contains("SET boundary_geom="));
        assertFalse(sql.contains("ST_Union"));
        assertFalse(sql.contains("ST_Envelope"));
    }

    @Test
    void primaryFarmDisplayRenameIsScopedAndPreservesStableIdentity() throws Exception {
        String sql = read(Path.of("..", "SQL", "rename_primary_farm_display.sql"));

        assertTrue(sql.contains("farm_name='长江农场'"));
        assertTrue(sql.contains("location_name='上海市崇明区'"));
        assertTrue(sql.contains("farm_code='GUANGMING_CHONGMING'"));
        assertTrue(sql.contains("replace(f.name, '光明区', '崇明区')"));
        assertTrue(sql.contains("f.farm_id=farm.id"));
        assertFalse(sql.contains("boundary_geom="));
        assertFalse(sql.contains("farm_code='CHANGJIANG"));
    }

    @Test
    void formalAssociationIsSelectiveAndProvenanced() throws Exception {
        String sql = read(Path.of("..", "SQL", "phase_pr20_primary_business_farm.sql"));

        assertTrue(sql.contains("farm_association_source='OWNER_CONFIRMED_PROJECT_DATASET'"));
        assertTrue(sql.contains("f.test_only=false"));
        assertTrue(sql.contains("f.test_run_id IS NULL"));
        assertTrue(sql.contains("p.test_only=false"));
        assertTrue(sql.contains("!~* '(TEST_ONLY|PR19|PR20|QA)'"));
        assertFalse(sql.contains("UPDATE public.busi_prescription_task"));
        assertFalse(sql.contains("UPDATE public.busi_prescription_task_file"));
    }

    @Test
    void fieldGeometryUsesShanghaiServiceAreaNotFarmPolygon() throws Exception {
        String source = read(Path.of("..", "smart-rice-business", "src", "main", "java",
                "com", "smartrice", "gis", "service", "impl", "SoilFieldServiceImpl.java"));

        assertTrue(source.contains("SpatialServiceAreaService spatialServiceAreaService"));
        assertTrue(source.contains("spatialServiceAreaService.requireWithinOrExplicitClip"));
        assertFalse(source.contains("farmScopeService.requireWithinOrExplicitClip"));
    }

    @Test
    void productCopyShowsConfiguredBusinessFarmWithoutRawEnums() throws Exception {
        String farmMapper = read(Path.of("..", "smart-rice-business", "src", "main", "java",
                "com", "smartrice", "gis", "mapper", "FarmMapper.java"));
        String header = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout", "ScreenHeader.vue"));
        String digitalPaddy = read(Path.of("..", "..", "web", "src", "views", "Screen", "digital-paddy", "index.vue"));
        String regionPanel = read(Path.of("..", "..", "web", "src", "views", "Screen", "digital-paddy",
                "RegionInfoPanel.vue"));
        String request = read(Path.of("..", "..", "web", "src", "utils", "request.ts"));
        String weather = read(Path.of("..", "..", "web", "src", "Layout", "screen-layout", "WeatherCityInfo.vue"));

        assertFalse(header.contains("光明农场"));
        assertTrue(regionPanel.contains("{{ currentFarmName }}"));
        assertTrue(regionPanel.contains("farmStore.activeFarm?.farmName?.trim()"));
        assertFalse(header.contains("服务范围"));
        assertFalse(header.contains("空间处方服务"));
        assertFalse(header.contains("生产经营"));
        assertTrue(regionPanel.contains("<span class=\"summary-label\">当前农场</span>"));
        assertTrue(regionPanel.contains("{{ currentFarmName }}"));
        assertFalse(digitalPaddy.contains("默认农场尚未配置"));
        assertFalse(request.contains("默认农场尚未配置"));
        assertFalse(header.contains("OWNER_CONFIRMED"));
        assertFalse(header.contains("UNRESOLVED"));
        assertTrue(weather.contains("cityName: '崇明区'"));
        assertFalse(weather.contains("cityName: '光明区'"));
        assertEquals(4, occurrences(farmMapper, "THEN '长江农场' ELSE f.farm_name END AS farmName"));
        assertEquals(4, occurrences(farmMapper, "THEN '上海市崇明区' ELSE f.location_name END AS locationName"));
    }

    private static int occurrences(String value, String token) {
        return (value.length() - value.replace(token, "").length()) / token.length();
    }

    private static String read(Path path) throws Exception {
        return Files.readString(path.normalize(), StandardCharsets.UTF_8);
    }
}
