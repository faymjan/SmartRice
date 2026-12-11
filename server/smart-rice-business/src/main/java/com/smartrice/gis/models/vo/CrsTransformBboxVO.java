package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * 包围盒转换结果（默认 WGS84：west/south/east/north）。
 * 坐标以十进制字符串返回，避免 Double 序列化精度损失。
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CrsTransformBboxVO implements Serializable {

    private Integer sourceEpsg;
    private Integer targetEpsg;

    private String west;
    private String south;
    private String east;
    private String north;
}
