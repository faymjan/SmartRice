package com.smartrice.gis.models.enums;


/**
 * 路线类型 (默认0)
 */

import java.util.Arrays;
import java.util.List;

/**
 * @description 驾车路径规划-路线类型枚举
 * 可选值:
 * 0：最快路线（默认）
 * 1：最短路线
 * 2：避开高速
 * 3：步行
 */

public enum DriverPlaningStyleEnum {
    //define
    FAST("0", "最快路线（默认）"),
    SHORT("1", "最短路线"),
    AVOID_HIGHWAY("2", "避开高速"),
    WALK("3", "步行");

    //properties
    private final String code;
    private final String desc;

    //getter
    public String getCode() {
        return code;
    }

    public String getDesc() {
        return desc;
    }

    DriverPlaningStyleEnum(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }

    //static methods
    public static DriverPlaningStyleEnum getByCode(String code) {
        for (DriverPlaningStyleEnum value : DriverPlaningStyleEnum.values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static List<DriverPlaningStyleEnum> getAll() {
        return Arrays.asList(DriverPlaningStyleEnum.values());
    }
}
