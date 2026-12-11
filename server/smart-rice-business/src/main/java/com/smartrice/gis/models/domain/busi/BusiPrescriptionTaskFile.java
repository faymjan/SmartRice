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
@TableName("busi_prescription_task_file")
public class BusiPrescriptionTaskFile implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("task_id")
    private Long taskId;

    @TableField("file_role")
    private String fileRole;

    @TableField("original_name")
    private String originalName;

    @TableField("storage_path")
    private String storagePath;

    @TableField("farm_id")
    private Long farmId;

    @TableField("scope_status")
    private String scopeStatus;

    @TableField(value = "footprint_geojson", typeHandler = JsonbStringTypeHandler.class)
    private String footprintGeojson;

    @TableField("source_crs")
    private String sourceCrs;

    @TableField("scoped_storage_path")
    private String scopedStoragePath;

    @TableField("scope_reason")
    private String scopeReason;

    @TableField("file_size")
    private Long fileSize;

    @TableField("mime_type")
    private String mimeType;

    @TableField("create_time")
    private Date createTime;

    @TableField("update_time")
    private Date updateTime;

    @TableField("create_by")
    private String createBy;

    @TableField("update_by")
    private String updateBy;

    @TableField("remark")
    private String remark;
}
