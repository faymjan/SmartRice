package com.smartrice.gis.models.enums;

import lombok.Getter;

@Getter
public enum PrescriptionTaskStatusEnum {
    DRAFT("draft", "草稿"),
    SCENE_READY("scene_ready", "已检索影像"),
    RUNNING("running", "生成中"),
    SUCCESS("success", "成功"),
    FAILED("failed", "失败");

    private final String code;
    private final String label;

    PrescriptionTaskStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static PrescriptionTaskStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (PrescriptionTaskStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static boolean isEditable(String status) {
        return DRAFT.code.equals(status)
                || SCENE_READY.code.equals(status)
                || FAILED.code.equals(status);
    }

    public static boolean isDeletable(String status) {
        return !RUNNING.code.equals(status);
    }

    public static boolean isGeneratable(String status) {
        return DRAFT.code.equals(status)
                || SCENE_READY.code.equals(status)
                || FAILED.code.equals(status);
    }
}
