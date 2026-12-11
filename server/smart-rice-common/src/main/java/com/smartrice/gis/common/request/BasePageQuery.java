package com.smartrice.gis.common.request;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * 分页查询参数基类
 */
@Data
@AllArgsConstructor
@NoArgsConstructor
public class BasePageQuery implements Serializable {
    private static final long serialVersionUID = -8737324155960834785L;

    /**
     * 页码（分页查询时使用，默认 1）
     */
    private Integer pageNum = 1;

    /**
     * 每页大小（分页查询时使用，默认 10）
     */
    private Integer pageSize = 10;
}
