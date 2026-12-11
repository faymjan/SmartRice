package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/**
 * busi_prescription_task.status
 */
@Getter
public enum BusiTaskStatusEnum {
    DRAFT("draft", "草稿"),
    SCENE_READY("scene_ready", "已检索影像"),
    RUNNING("running", "生成中"),
    SUCCESS("success", "成功"),
    FAILED("failed", "失败"),
    CANCELLED("cancelled", "已取消");

    private final String code;
    private final String label;

    BusiTaskStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiTaskStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiTaskStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiTaskStatusEnum require(String code) {
        BusiTaskStatusEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid busi task status: " + code);
        }
        return value;
    }
}
