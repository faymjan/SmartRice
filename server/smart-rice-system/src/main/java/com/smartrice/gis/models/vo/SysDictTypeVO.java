package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysDictTypeVO implements Serializable {
    private Long dictId;
    private String dictName;
    private String dictType;
    private String remark;
}
