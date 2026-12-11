package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
@TableName("tb_wms_service")
public class TbWmsService implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;

    @TableField("parent_id")
    private Long parentId;

    @TableField("node_type")
    private Integer nodeType;

    @TableField("name")
    private String name;

    @TableField("style_name")
    private String styleName;

    @TableField("service_params")
    private String serviceParams;

    @TableField("geoserver_workspace")
    private String geoserverWorkspace;

    @TableField("geoserver_layer_name")
    private String geoserverLayerName;

    @TableField("geoserver_wms_url")
    private String geoserverWmsUrl;

    @TableField("farm_id")
    private Long farmId;

    @TableField("task_id")
    private Long taskId;

    @TableField("scope_status")
    private String scopeStatus;

    @TableField("geoserver_wms_max_zoom")
    private Integer geoserverWmsMaxZoom;

    @TableField("geoserver_wms_min_zoom")
    private Integer geoserverWmsMinZoom;

    @TableField("other_params")
    private String otherParams;

    @TableField("status")
    private Integer status;

    @TableField("sort")
    private Integer sort;

    @TableField("remark")
    private String remark;

    @TableField("create_time")
    private Date createTime;

    @TableField("create_by")
    private String createBy;

    @TableField("update_time")
    private Date updateTime;

    @TableField("update_by")
    private String updateBy;
}
