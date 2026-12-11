package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.util.Date;

@Data
@TableName("busi_farm")
public class BusiFarm {
    @TableId(value = "id", type = IdType.ASSIGN_ID)
    private Long id;
    @TableField("farm_code")
    private String farmCode;
    @TableField("farm_name")
    private String farmName;
    @TableField("location_name")
    private String locationName;
    @TableField("identity_source")
    private String identitySource;
    @TableField(value = "boundary_geom", select = false)
    private String boundaryGeom;
    @TableField("boundary_status")
    private String boundaryStatus;
    @TableField("boundary_version")
    private Long boundaryVersion;
    @TableField("boundary_hash")
    private String boundaryHash;
    @TableField("status")
    private String status;
    @TableField("test_only")
    private Boolean testOnly;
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
