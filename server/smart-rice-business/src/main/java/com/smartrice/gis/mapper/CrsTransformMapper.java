package com.smartrice.gis.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/**
 * PostGIS 坐标系转换（无实体表，仅空间函数查询）。
 * 坐标参数以文本传入，由 PostgreSQL {@code ::float8} 解析，避免 Java Double 中间精度损失。
 */
public interface CrsTransformMapper {

    @Select("""
            SELECT EXISTS(
                SELECT 1 FROM spatial_ref_sys WHERE srid = #{srid}
            )
            """)
    boolean existsSrid(@Param("srid") int srid);

    /**
     * 将源 CRS 下轴对齐 Envelope 变换到目标 CRS，返回外接矩形（文本坐标）。
     */
    @Select("""
            SELECT ST_XMin(g)::text AS west,
                   ST_YMin(g)::text AS south,
                   ST_XMax(g)::text AS east,
                   ST_YMax(g)::text AS north
            FROM (
                SELECT ST_Transform(
                           ST_MakeEnvelope(
                               LEAST(#{minX}::float8, #{maxX}::float8),
                               LEAST(#{minY}::float8, #{maxY}::float8),
                               GREATEST(#{minX}::float8, #{maxX}::float8),
                               GREATEST(#{minY}::float8, #{maxY}::float8),
                               #{sourceEpsg}
                           ),
                           #{targetEpsg}
                       ) AS g
            ) t
            """)
    Map<String, Object> transformEnvelope(@Param("sourceEpsg") int sourceEpsg,
                                          @Param("targetEpsg") int targetEpsg,
                                          @Param("minX") String minX,
                                          @Param("minY") String minY,
                                          @Param("maxX") String maxX,
                                          @Param("maxY") String maxY);

    /**
     * 同 CRS：仅规范化包围盒（LEAST/GREATEST），仍由 SQL 解析字符串。
     */
    @Select("""
            SELECT LEAST(#{minX}::float8, #{maxX}::float8)::text AS west,
                   LEAST(#{minY}::float8, #{maxY}::float8)::text AS south,
                   GREATEST(#{minX}::float8, #{maxX}::float8)::text AS east,
                   GREATEST(#{minY}::float8, #{maxY}::float8)::text AS north
            """)
    Map<String, Object> normalizeEnvelope(@Param("minX") String minX,
                                          @Param("minY") String minY,
                                          @Param("maxX") String maxX,
                                          @Param("maxY") String maxY);
}
