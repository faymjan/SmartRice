package com.smartrice.gis.models.domain.busi;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.smartrice.gis.mybatis.handler.JsonbStringTypeHandler;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName(value = "busi_task_cleanup_job", autoResultMap = true)
public class BusiTaskCleanupJob implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("task_id")
    private Long taskId;

    @TableField("algorithm_mode")
    private String algorithmMode;

    @TableField("status")
    private String status;

    @TableField("attempt")
    private Integer attempt;

    @TableField("max_attempt")
    private Integer maxAttempt;

    @TableField(value = "snapshot", typeHandler = JsonbStringTypeHandler.class)
    private String snapshot;

    @TableField("last_error")
    private String lastError;

    @TableField("created_time")
    private Date createdTime;

    @TableField("updated_time")
    private Date updatedTime;

    @TableField("started_time")
    private Date startedTime;

    @TableField("finished_time")
    private Date finishedTime;
}
