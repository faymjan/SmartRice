package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_analysis_run.status */
@Getter
public enum BusiRunStatusEnum {
    CREATED("created", "已创建"),
    RUNNING("running", "运行中"),
    SUCCEEDED("succeeded", "成功"),
    FAILED("failed", "失败"),
    CANCELLED("cancelled", "已取消");

    private final String code;
    private final String label;

    BusiRunStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiRunStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiRunStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiRunStatusEnum require(String code) {
        BusiRunStatusEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid busi run status: " + code);
        }
        return value;
    }
}
