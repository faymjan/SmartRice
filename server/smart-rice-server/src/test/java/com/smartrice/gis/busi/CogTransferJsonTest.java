package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.service.prescription.CogTransferJson;
import org.junit.jupiter.api.Test;

import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * T1：cog_transfer JSONB 契约（先锁行为再回归）。
 */
class CogTransferJsonTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void parse_emptyOrBlank_returnsEmptyMap() {
        assertTrue(CogTransferJson.parse(mapper, null).isEmpty());
        assertTrue(CogTransferJson.parse(mapper, "").isEmpty());
        assertTrue(CogTransferJson.parse(mapper, "{}").isEmpty());
        assertTrue(CogTransferJson.isEmpty(CogTransferJson.parse(mapper, "{}")));
    }

    @Test
    void writeAndParse_roundTrip_preservesStatus() {
        Map<String, Object> cog = new LinkedHashMap<>();
        cog.put("status", CogTransferJson.STATUS_SUCCESS);
        cog.put("progress", 100);
        cog.put("cogPath", "D:/data/prescription-upload/1/input_cog.tif");
        String raw = CogTransferJson.write(mapper, cog);
        Map<String, Object> back = CogTransferJson.parse(mapper, raw);
        assertEquals(CogTransferJson.STATUS_SUCCESS, CogTransferJson.statusOf(back));
        assertEquals(100, ((Number) back.get("progress")).intValue());
        assertFalse(CogTransferJson.isEmpty(back));
    }

    @Test
    void isEmpty_trueWhenNoStatus() {
        Map<String, Object> cog = new LinkedHashMap<>();
        cog.put("message", "x");
        assertTrue(CogTransferJson.isEmpty(cog));
        cog.put("status", "pending");
        assertFalse(CogTransferJson.isEmpty(cog));
    }

    @Test
    void touchUpdate_setsUpdateTime() {
        Map<String, Object> cog = new LinkedHashMap<>();
        CogTransferJson.touchUpdate(cog);
        assertNotNull(cog.get("updateTime"));
    }
}
