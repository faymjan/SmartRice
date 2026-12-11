package com.smartrice.gis.models.enums;

import lombok.Getter;

@Getter
public enum PlantingPlanStatusEnum {
    DRAFT("draft", "草稿"),
    RUNNING("running", "分析中"),
    SUCCESS("success", "成功"),
    FAILED("failed", "失败");

    private final String code;
    private final String label;

    PlantingPlanStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static PlantingPlanStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (PlantingPlanStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static boolean isEditable(String status) {
        return DRAFT.code.equals(status) || FAILED.code.equals(status);
    }

    public static boolean isDeletable(String status) {
        return !RUNNING.code.equals(status);
    }

    public static boolean isAnalyzable(String status) {
        return DRAFT.code.equals(status) || FAILED.code.equals(status);
    }
}
