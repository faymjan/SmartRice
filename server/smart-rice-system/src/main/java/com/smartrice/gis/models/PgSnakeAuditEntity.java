package com.smartrice.gis.models;

import com.baomidou.mybatisplus.annotation.TableField;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

/**
 * 与 PostgreSQL {@code public.sql} 蛇形列名对齐的审计字段基类。
 * 供 sys_dict_data / sys_dict_type / sys_user / sys_config 等表使用。
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class PgSnakeAuditEntity implements Serializable {
    private static final long serialVersionUID = 1L;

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
