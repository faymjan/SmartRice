package com.smartrice.gis.models.vo;

import lombok.Data;

import java.util.List;

/**
 * POI检索结果
 */
@Data
public class PoiSearchResultVO {
    //总数
    private Integer total;
    //开始
    private Integer pageNo;
    //分页大小
    private Integer pageSize;
    //数据
    private List<PoiSearchInfoVO> rows;
}
