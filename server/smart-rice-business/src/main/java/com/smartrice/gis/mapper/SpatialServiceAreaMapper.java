package com.smartrice.gis.mapper;

import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface SpatialServiceAreaMapper {
    @Select("""
            SELECT id, area_code AS areaCode, area_name AS areaName,
                   ST_AsGeoJSON(boundary_geom) AS boundaryGeojson, crs,
                   source_provider AS sourceProvider, source_service AS sourceService,
                   source_admin_code AS sourceAdminCode,
                   source_original_crs AS sourceOriginalCrs,
                   source_service_version AS sourceServiceVersion,
                   source_retrieved_at::text AS sourceRetrievedAt,
                   source_payload_hash AS sourcePayloadHash,
                   boundary_source AS boundarySource, boundary_version AS boundaryVersion,
                   boundary_hash AS boundaryHash, boundary_status AS boundaryStatus, status
            FROM spatial_service_area
            WHERE area_code=#{code} AND status='ACTIVE'
            """)
    SpatialServiceAreaVO selectActiveByCode(@Param("code") String code);

    @Select("""
            SELECT CASE WHEN boundary_status='VALID' AND boundary_geom IS NOT NULL
                         AND NOT ST_IsEmpty(boundary_geom) AND ST_IsValid(boundary_geom)
                         AND ST_SRID(boundary_geom)=4326
                         AND GeometryType(boundary_geom) IN ('POLYGON','MULTIPOLYGON')
                        THEN true ELSE false END
            FROM spatial_service_area WHERE area_code=#{code} AND status='ACTIVE'
            """)
    Boolean isBoundaryEligible(@Param("code") String code);

    @Select("""
            WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326) geom),
                 a AS (SELECT boundary_geom FROM spatial_service_area
                       WHERE area_code=#{code} AND status='ACTIVE' AND boundary_status='VALID')
            SELECT CASE
              WHEN g.geom IS NULL OR ST_IsEmpty(g.geom) OR NOT ST_IsValid(g.geom) THEN 'UNKNOWN'
              WHEN ST_CoveredBy(g.geom,a.boundary_geom)
                   OR ST_Area(ST_Difference(g.geom,a.boundary_geom)::geography) <= 0.000001
                THEN 'WITHIN'
              WHEN ST_Intersects(g.geom,a.boundary_geom) THEN 'PARTIAL_OVERLAP'
              ELSE 'OUTSIDE' END
            FROM g CROSS JOIN a
            """)
    String classifyGeoJson(@Param("code") String code, @Param("geojson") String geojson);

    @Select("""
            WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326) geom),
                 a AS (SELECT boundary_geom FROM spatial_service_area
                       WHERE area_code=#{code} AND status='ACTIVE' AND boundary_status='VALID')
            SELECT ST_AsGeoJSON(ST_Multi(ST_CollectionExtract(ST_Intersection(g.geom,a.boundary_geom),3)))
            FROM g CROSS JOIN a
            """)
    String clipGeoJson(@Param("code") String code, @Param("geojson") String geojson);

    @Select("""
            SELECT CASE WHEN f.geom IS NOT NULL AND ST_IsValid(f.geom) AND ST_SRID(f.geom)=4326
                         AND ST_CoveredBy(f.geom,a.boundary_geom) THEN true ELSE false END
            FROM tb_soil_field f CROSS JOIN spatial_service_area a
            WHERE f.id=#{fieldId} AND a.area_code=#{code} AND a.status='ACTIVE'
              AND a.boundary_status='VALID'
            """)
    Boolean isFieldWithin(@Param("code") String code, @Param("fieldId") Long fieldId);
}
