package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_prescription_task.execution_mode */
@Getter
public enum BusiExecutionModeEnum {
    QUANTITATIVE("quantitative", "定量"),
    QUALITATIVE("qualitative", "定性");

    private final String code;
    private final String label;

    BusiExecutionModeEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiExecutionModeEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiExecutionModeEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiExecutionModeEnum require(String code) {
        BusiExecutionModeEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid execution mode: " + code);
        }
        return value;
    }
}
