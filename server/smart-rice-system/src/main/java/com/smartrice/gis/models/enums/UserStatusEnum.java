package com.smartrice.gis.models.enums;

import lombok.Getter;

@Getter
public enum UserStatusEnum {
    DISABLED("0", "disabled"),
    ENABLED("1", "enabled"),
    FROZEN("2", "frozen");

    private final String value;
    private final String desc;

    UserStatusEnum(String value, String desc) {
        this.value = value;
        this.desc = desc;
    }

    public static UserStatusEnum getUserStatusByValue(String value) {
        if (value == null) {
            return null;
        }
        for (UserStatusEnum status : values()) {
            if (status.value.equals(value)) {
                return status;
            }
        }
        return null;
    }
}
