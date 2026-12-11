package com.smartrice.gis.models.vo;

import lombok.Builder;
import lombok.Data;

/**
 * 田块统计 BO
 */
@Builder
@Data
public class FieldStatisticVO {
    // 正式业务田块总数（包含空间信息待完善的田块）
    private Long total;
    // 可安全渲染和定位的田块数
    private Long locatableTotal;
    // 空间信息待完善的正式业务田块数
    private Long spatialIssueTotal;
    // 已持久化业务面积汇总（平方米）
    private Double totalArea;
    // 面积汇总覆盖的正式业务田块数
    private Long areaScopeCount;
    // 面积数据来源与用户可见标签
    private String areaSource;
    private String areaLabel;
}
