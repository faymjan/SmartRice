package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_prescription_task.scene_search_status */
@Getter
public enum BusiSceneSearchStatusEnum {
    IDLE("idle", "未检索"),
    SEARCHING("searching", "检索中"),
    READY("ready", "已就绪"),
    FAILED("failed", "检索失败");

    private final String code;
    private final String label;

    BusiSceneSearchStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiSceneSearchStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiSceneSearchStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiSceneSearchStatusEnum require(String code) {
        BusiSceneSearchStatusEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid scene search status: " + code);
        }
        return value;
    }
}
