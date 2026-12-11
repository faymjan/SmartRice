package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/**
 * busi_prescription_task.algorithm_mode / busi_analysis_run.algorithm_type
 */
@Getter
public enum BusiAlgorithmModeEnum {
    SATELLITE("satellite", "卫星处方"),
    RGB("rgb", "RGB影像"),
    UAV_MULTISPECTRAL("uav_multispectral", "无人机多光谱");

    private final String code;
    private final String label;

    BusiAlgorithmModeEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiAlgorithmModeEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiAlgorithmModeEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiAlgorithmModeEnum require(String code) {
        BusiAlgorithmModeEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid busi algorithm mode: " + code);
        }
        return value;
    }
}
