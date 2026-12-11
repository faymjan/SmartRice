package com.smartrice.gis.common.response;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;

/**
 * 分页查询结果返回类,包含字段:
 * code: 状态码
 * msg: 消息
 * rows: 分页数据
 * total: 总条数
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class PageResult<T> implements Serializable {
    private static final long serialVersionUID = 8475236901452364871L;

    /**
     * 状态码
     */
    private Integer code;

    /**
     * 消息
     */
    private String msg;

    /**
     * 分页数据
     */
    private List<T> rows;

    /**
     * 总条数
     */
    private Long total;

    /**
     * 成功返回结果
     */
    public static <T> PageResult<T> success() {
        return new PageResult<>(200, "操作成功", null, 0L);
    }

    /**
     * 成功返回结果（带分页数据）
     */
    public static <T> PageResult<T> success(List<T> rows, Long total) {
        return new PageResult<>(200, "操作成功", rows, total);
    }

    /**
     * 成功返回结果（自定义消息和分页数据）
     */
    public static <T> PageResult<T> success(String msg, List<T> rows, Long total) {
        return new PageResult<>(200, msg, rows, total);
    }

    /**
     * 失败返回结果
     */
    public static <T> PageResult<T> error() {
        return new PageResult<>(500, "操作失败", null, 0L);
    }

    /**
     * 失败返回结果（自定义消息）
     */
    public static <T> PageResult<T> error(String msg) {
        return new PageResult<>(500, msg, null, 0L);
    }

    /**
     * 失败返回结果（自定义状态码和消息）
     */
    public static <T> PageResult<T> error(Integer code, String msg) {
        return new PageResult<>(code, msg, null, 0L);
    }
}
