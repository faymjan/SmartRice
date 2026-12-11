package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_prescription_task_file.file_role */
@Getter
public enum BusiFileRoleEnum {
    IMAGE("image", "主影像"),
    IMAGE_R("image_r", "R波段"),
    IMAGE_G("image_g", "G波段"),
    IMAGE_B("image_b", "B波段"),
    IMAGE_RE("image_re", "红边"),
    IMAGE_NIR("image_nir", "近红外"),
    BOUNDARY("boundary", "边界"),
    ZIP("zip", "压缩包");

    private final String code;
    private final String label;

    BusiFileRoleEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiFileRoleEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiFileRoleEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiFileRoleEnum require(String code) {
        BusiFileRoleEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid file role: " + code);
        }
        return value;
    }
}
