package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbPrescriptionTask;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.Collection;
import java.util.List;

public interface PrescriptionTaskMapper extends BaseMapper<TbPrescriptionTask> {

    @Select("""
            SELECT id,
                   code,
                   (SELECT count(*) FROM tb_soil_field ordered WHERE ordered.farm_id=tb_soil_field.farm_id AND ordered.test_only=false AND ordered.id<=tb_soil_field.id) AS displaySequence,
                   name,
                   crop_type AS cropType,
                   area::text AS area,
                   ST_AsGeoJSON(geom) AS geom
            FROM tb_soil_field
            WHERE geom IS NOT NULL
              AND test_only = false
              AND ST_IsValid(geom) AND ST_SRID(geom) = 4326
              AND farm_id = #{farmId}
              AND scope_status = 'VALID'
              AND EXISTS (
                  SELECT 1 FROM spatial_service_area area
                  WHERE area.area_code = #{serviceAreaCode} AND area.status = 'ACTIVE'
                    AND ST_CoveredBy(tb_soil_field.geom, area.boundary_geom)
              )
              AND ST_Intersects(
                    geom,
                    ST_MakeEnvelope(#{minLng}, #{minLat}, #{maxLng}, #{maxLat}, 4326)
                  )
            ORDER BY area DESC
            """)
    List<ScreenSoilFieldVO> selectFieldsByBbox(@Param("farmId") Long farmId,
                                               @Param("serviceAreaCode") String serviceAreaCode,
                                               @Param("minLng") double minLng,
                                               @Param("minLat") double minLat,
                                               @Param("maxLng") double maxLng,
                                               @Param("maxLat") double maxLat);

    @Select("""
            <script>
            SELECT id,
                   name,
                   code,
                   crop_type AS cropType,
                   COALESCE(area, 0) AS area,
                   ST_X(ST_PointOnSurface(geom)) AS centerLng,
                   ST_Y(ST_PointOnSurface(geom)) AS centerLat
            FROM tb_soil_field
            WHERE geom IS NOT NULL
              AND test_only = false
              AND ST_IsValid(geom) AND ST_SRID(geom) = 4326
              AND farm_id = #{farmId}
              AND scope_status = 'VALID'
              AND EXISTS (
                  SELECT 1 FROM spatial_service_area area
                  WHERE area.area_code = #{serviceAreaCode} AND area.status = 'ACTIVE'
                    AND ST_CoveredBy(tb_soil_field.geom, area.boundary_geom)
              )
              AND id IN
              <foreach collection="fieldIds" item="id" open="(" separator="," close=")">
                  #{id}
              </foreach>
            </script>
            """)
    List<SoilFieldCentroidDTO> selectFieldCentroidsByIds(@Param("farmId") Long farmId,
                                                         @Param("serviceAreaCode") String serviceAreaCode,
                                                         @Param("fieldIds") Collection<Long> fieldIds);

    @Update("""
            UPDATE busi_prescription_task
            SET aoi_geom = ST_SetSRID(ST_GeomFromGeoJSON(#{geoJson}), 4326),
                aoi_geojson = #{geoJson}::jsonb
            WHERE id = #{taskId}
            """)
    int updateAoiGeom(@Param("taskId") Long taskId, @Param("geoJson") String geoJson);

    @Select("""
            <script>
            SELECT ST_AsGeoJSON(
                       ST_UnaryUnion(ST_Collect(ST_MakeValid(geom)))
                   ) AS aoiGeojson
            FROM tb_soil_field
            WHERE geom IS NOT NULL
              AND test_only = false
              AND ST_IsValid(geom) AND ST_SRID(geom) = 4326
              AND farm_id = #{farmId}
              AND scope_status = 'VALID'
              AND EXISTS (
                  SELECT 1 FROM spatial_service_area area
                  WHERE area.area_code = #{serviceAreaCode} AND area.status = 'ACTIVE'
                    AND ST_CoveredBy(tb_soil_field.geom, area.boundary_geom)
              )
              AND id IN
              <foreach collection="fieldIds" item="id" open="(" separator="," close=")">
                  #{id}
              </foreach>
            </script>
            """)
    String selectUnionAoiGeojsonByFieldIds(@Param("farmId") Long farmId,
                                           @Param("serviceAreaCode") String serviceAreaCode,
                                           @Param("fieldIds") Collection<Long> fieldIds);
}
