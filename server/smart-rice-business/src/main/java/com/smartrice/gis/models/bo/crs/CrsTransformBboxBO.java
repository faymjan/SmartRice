package com.smartrice.gis.models.bo.crs;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.io.Serializable;

/**
 * 包围盒坐标系转换请求（源 CRS → 目标 CRS，默认目标 4326）。
 * <p>
 * 坐标一律用字符串传递，避免 IEEE-754 Double 精度损失；由 PostGIS 侧做数值解析。
 */
@Data
public class CrsTransformBboxBO implements Serializable {

    /** 源坐标系 EPSG 代码，如 32650 */
    @NotNull(message = "sourceEpsg 不能为空")
    private Integer sourceEpsg;

    /** 目标坐标系 EPSG，默认 4326 */
    private Integer targetEpsg = 4326;

    /** 源 CRS 下 xmin（投影米或经度），十进制字符串 */
    @NotBlank(message = "minX 不能为空")
    private String minX;

    /** 源 CRS 下 ymin（投影米或纬度），十进制字符串 */
    @NotBlank(message = "minY 不能为空")
    private String minY;

    /** 源 CRS 下 xmax，十进制字符串 */
    @NotBlank(message = "maxX 不能为空")
    private String maxX;

    /** 源 CRS 下 ymax，十进制字符串 */
    @NotBlank(message = "maxY 不能为空")
    private String maxY;
}
