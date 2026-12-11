package com.smartrice.gis.service;

import java.util.List;

/**
 * 通用基础 Service 接口，提供实体到 VO 的转换默认实现
 * D-domain类型
 * V-VO类型
 */
public interface IBaseService<D, V> {

    /**
     * 将实体对象转换为指定 VO 类型
     *
     * @param source 源对象
     * @return 转换后的 VO 对象
     */
    V getVO(D source);

    /**
     * 将实体列表转换为指定 VO 类型列表
     *
     * @param sourceList 源对象列表
     * @return 转换后的 VO 列表
     */
    List<V> getVoList(List<D> sourceList);
}
