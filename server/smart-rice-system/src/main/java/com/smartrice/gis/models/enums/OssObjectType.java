package com.smartrice.gis.models.enums;

import lombok.Getter;
import org.springframework.util.StringUtils;

/**
 * minio-object-type
 */
public enum OssObjectType {
    //头像
    AVATAR("AVATAR", "头像"),
    //图片
    IMAGE("IMAGE", "图片"),
    //模型文件
    MODEL("MODEL", "模型文件"),
    //PDF
    PDF("PDF", "PDF文档"),
    //Markdown文档
    MARKDOWN("MARKDOWN", "Markdown文档");

    //类型编码
    @Getter
    private final String code;
    //类型描述
    @Getter
    private final String desc;


    OssObjectType(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }

    /**
     * 根据code获取枚举类对象
     */
    public static OssObjectType getByCode(String code) {
        if (StringUtils.isEmpty(code)) return null;
        for (OssObjectType value : OssObjectType.values()) {
            if (value.code.equals(code))
                return value;
        }
        return null;
    }

}
