package com.smartrice.gis.busi;

import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiArtifactStatusEnum;
import com.smartrice.gis.models.enums.busi.BusiExecutionModeEnum;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.models.enums.busi.BusiLayerKindEnum;
import com.smartrice.gis.models.enums.busi.BusiRunStatusEnum;
import com.smartrice.gis.models.enums.busi.BusiSceneSearchStatusEnum;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * P0：busi 枚举与 mode↔type 映射契约测试。
 */
class BusiEnumAndTypeMapperTest {

    @Test
    void taskStatus_codesMatchSqlCheck() {
        assertEquals("draft", BusiTaskStatusEnum.DRAFT.getCode());
        assertEquals("scene_ready", BusiTaskStatusEnum.SCENE_READY.getCode());
        assertEquals("running", BusiTaskStatusEnum.RUNNING.getCode());
        assertEquals("success", BusiTaskStatusEnum.SUCCESS.getCode());
        assertEquals("failed", BusiTaskStatusEnum.FAILED.getCode());
        assertEquals("cancelled", BusiTaskStatusEnum.CANCELLED.getCode());
        assertEquals(BusiTaskStatusEnum.RUNNING, BusiTaskStatusEnum.require("running"));
        assertThrows(IllegalArgumentException.class, () -> BusiTaskStatusEnum.require("nope"));
        assertNull(BusiTaskStatusEnum.fromCode("unknown"));
    }

    @Test
    void algorithmMode_andMessageType_roundTrip() {
        assertEquals(AlgorithmModeTypeMapper.TYPE_RGB, AlgorithmModeTypeMapper.toMessageType("rgb"));
        assertEquals(AlgorithmModeTypeMapper.TYPE_SATELLITE, AlgorithmModeTypeMapper.toMessageType("satellite"));
        assertEquals(AlgorithmModeTypeMapper.TYPE_UAV, AlgorithmModeTypeMapper.toMessageType("uav_multispectral"));
        assertEquals(BusiAlgorithmModeEnum.RGB, AlgorithmModeTypeMapper.toAlgorithmMode("rgb_prescription"));
        assertEquals(BusiAlgorithmModeEnum.SATELLITE, AlgorithmModeTypeMapper.toAlgorithmMode("satellite_prescription"));
        assertEquals(BusiAlgorithmModeEnum.UAV_MULTISPECTRAL, AlgorithmModeTypeMapper.toAlgorithmMode("uav_prescription"));
        assertThrows(IllegalArgumentException.class, () -> AlgorithmModeTypeMapper.toMessageType("bad"));
        assertThrows(IllegalArgumentException.class, () -> AlgorithmModeTypeMapper.toAlgorithmMode("bad"));
    }

    @Test
    void runStatus_andOthers_requireRejectInvalid() {
        assertEquals("succeeded", BusiRunStatusEnum.SUCCEEDED.getCode());
        assertEquals("idle", BusiSceneSearchStatusEnum.IDLE.getCode());
        assertEquals("quantitative", BusiExecutionModeEnum.QUANTITATIVE.getCode());
        assertEquals("image", BusiFileRoleEnum.IMAGE.getCode());
        assertEquals("prescription_map", BusiLayerKindEnum.PRESCRIPTION_MAP.getCode());
        assertEquals("ready", BusiArtifactStatusEnum.READY.getCode());
        assertThrows(IllegalArgumentException.class, () -> BusiRunStatusEnum.require("ok"));
        assertThrows(IllegalArgumentException.class, () -> BusiFileRoleEnum.require("xxx"));
    }
}
