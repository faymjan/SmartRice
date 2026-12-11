package com.smartrice.gis.models.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.smartrice.gis.models.PgSnakeAuditEntity;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@EqualsAndHashCode(callSuper = true)
@TableName("sys_dict_type")
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysDictType extends PgSnakeAuditEntity implements Serializable {
    @TableField(exist = false)
    private static final long serialVersionUID = 1L;

    @TableId(value = "dict_id", type = IdType.ASSIGN_ID)
    private Long dictId;

    @TableField("dict_name")
    private String dictName;

    @TableField("dict_type")
    private String dictType;

}
