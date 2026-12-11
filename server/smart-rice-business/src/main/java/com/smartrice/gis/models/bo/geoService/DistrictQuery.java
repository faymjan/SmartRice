package com.smartrice.gis.models.bo.geoService;

import jakarta.validation.constraints.NotEmpty;
import lombok.Builder;
import lombok.Data;

/**
 * 行政区划查询参数
 */
@Data
@Builder
public class DistrictQuery {
    /**
     * 关键字，必须为行政区划编码
     * 无默认值
     */
    @NotEmpty(message = "行政区划编码不能为空")
    private String keyword;

    /**
     * 设置显示下级行政区级数（行政区级别包括：国家、省/直辖市、市、区/县多级数据）
     * 可选值：0、1、2、3
     * 0：不返回下级行政区
     * 1：返回下一级行政区
     * 2：返回下两级行政区
     * 3：返回下三级行政区
     * 默认值：0
     */
    @Builder.Default
    private Integer childLevel = 0;

    /**
     * 是否需要轮廓数据
     * 可选值：true、false
     * true：返回轮廓数据
     * false：不返回轮廓数据
     * 默认值：false
     */
    @Builder.Default
    private Boolean extensions = false;
}
