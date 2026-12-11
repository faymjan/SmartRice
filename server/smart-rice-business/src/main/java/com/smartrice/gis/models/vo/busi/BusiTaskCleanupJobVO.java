package com.smartrice.gis.models.vo.busi;

import lombok.Data;

import java.util.Date;

@Data
public class BusiTaskCleanupJobVO {
    private String id;
    private String taskId;
    private String algorithmMode;
    private String status;
    private Integer attempt;
    private Integer maxAttempt;
    private String lastError;
    /** 删除前资源快照 JSON（路径/objectKey 等），便于运维回溯 */
    private String snapshot;
    private Date createdTime;
    private Date updatedTime;
    private Date startedTime;
    private Date finishedTime;
}
