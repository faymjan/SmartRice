package com.smartrice.gis.models.enums;

import lombok.Getter;

@Getter
public enum PrescriptionAlgorithmModeEnum {
    SATELLITE("satellite", "卫星处方"),
    RGB("rgb", "RGB影像"),
    UAV_MULTISPECTRAL("uav_multispectral", "无人机多光谱");

    private final String code;
    private final String label;

    PrescriptionAlgorithmModeEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static PrescriptionAlgorithmModeEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (PrescriptionAlgorithmModeEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static boolean isValid(String code) {
        return fromCode(code) != null;
    }
}
