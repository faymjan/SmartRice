package com.smartrice.gis.busi;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PlantingPlanMapperContractTest {
    @Test
    void nullableFarmFilterHasExplicitPostgresTypeAndRemainsOptional() throws Exception {
        String source = Files.readString(Path.of("..", "smart-rice-business", "src", "main", "java",
                "com", "smartrice", "gis", "mapper", "PlantingPlanMapper.java"), StandardCharsets.UTF_8);

        assertTrue(source.contains("CAST(#{farmId} AS bigint) IS NULL OR farm_id = #{farmId}"));
        assertFalse(source.contains("AND (#{farmId} IS NULL OR farm_id = #{farmId})"));
    }
}
