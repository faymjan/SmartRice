package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** JSON 附属状态：zip_package / archive_manifest / cog_transfer */
@Getter
public enum BusiArtifactStatusEnum {
    PENDING("pending", "待处理"),
    RUNNING("running", "进行中"),
    READY("ready", "就绪"),
    SUCCESS("success", "成功"),
    FAILED("failed", "失败"),
    CANCELLED("cancelled", "已取消");

    private final String code;
    private final String label;

    BusiArtifactStatusEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiArtifactStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiArtifactStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiArtifactStatusEnum require(String code) {
        BusiArtifactStatusEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid artifact status: " + code);
        }
        return value;
    }
}
