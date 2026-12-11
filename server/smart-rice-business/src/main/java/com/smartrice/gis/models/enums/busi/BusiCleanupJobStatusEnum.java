package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_task_cleanup_job.status */
@Getter
public enum BusiCleanupJobStatusEnum {
    PENDING("pending"),
    RUNNING("running"),
    SUCCEEDED("succeeded"),
    FAILED("failed");

    private final String code;

    BusiCleanupJobStatusEnum(String code) {
        this.code = code;
    }

    public static BusiCleanupJobStatusEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiCleanupJobStatusEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }
}
