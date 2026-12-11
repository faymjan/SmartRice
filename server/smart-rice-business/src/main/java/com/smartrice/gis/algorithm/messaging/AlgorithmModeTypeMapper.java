package com.smartrice.gis.algorithm.messaging;

import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;

/**
 * algorithm_mode ↔ Redis envelope.type 映射（与 备注/路由表规则.txt 一致）。
 */
public final class AlgorithmModeTypeMapper {

    public static final String TYPE_RGB = "rgb_prescription";
    public static final String TYPE_SATELLITE = "satellite_prescription";
    public static final String TYPE_UAV = "uav_prescription";

    private AlgorithmModeTypeMapper() {}

    public static String toMessageType(BusiAlgorithmModeEnum mode) {
        if (mode == null) {
            throw new IllegalArgumentException("algorithm mode required");
        }
        return switch (mode) {
            case RGB -> TYPE_RGB;
            case SATELLITE -> TYPE_SATELLITE;
            case UAV_MULTISPECTRAL -> TYPE_UAV;
        };
    }

    public static String toMessageType(String algorithmModeCode) {
        return toMessageType(BusiAlgorithmModeEnum.require(algorithmModeCode));
    }

    public static BusiAlgorithmModeEnum toAlgorithmMode(String messageType) {
        if (TYPE_RGB.equals(messageType)) {
            return BusiAlgorithmModeEnum.RGB;
        }
        if (TYPE_SATELLITE.equals(messageType)) {
            return BusiAlgorithmModeEnum.SATELLITE;
        }
        if (TYPE_UAV.equals(messageType)) {
            return BusiAlgorithmModeEnum.UAV_MULTISPECTRAL;
        }
        throw new IllegalArgumentException("unknown message type: " + messageType);
    }
}
