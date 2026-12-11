package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.Collection;
import java.util.List;

public interface PlantingPlanMapper extends BaseMapper<TbPlantingPlan> {

    @Select("SELECT id FROM tb_planting_plan WHERE id = #{id} FOR UPDATE")
    @Options(useCache = false, flushCache = Options.FlushCachePolicy.TRUE)
    Long lockById(@Param("id") Long id);

    @Select("""
            SELECT id FROM tb_planting_plan
            WHERE status = 'running'
              AND execution_storage_namespace = #{storageNamespace}
            ORDER BY update_time ASC
            LIMIT #{limit}
            """)
    List<Long> selectRunningCultivationPlanIds(@Param("storageNamespace") String storageNamespace,
                                               @Param("limit") int limit);

    @Update("""
            UPDATE tb_planting_plan SET algorithm_task_id=NULL, algorithm_report_id=NULL,
            pdf_object_key=NULL, result_summary=NULL, result_json=NULL,
            error_message=NULL, analyze_end_time=NULL WHERE id=#{id}
            """)
    int clearAnalysisOutputs(@Param("id") Long id);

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
              AND ST_IsValid(geom) AND ST_SRID(geom)=4326
              AND (CAST(#{farmId} AS bigint) IS NULL OR farm_id = #{farmId})
              AND EXISTS (
                    SELECT 1 FROM spatial_service_area area
                    WHERE area.area_code = #{serviceAreaCode}
                      AND area.status = 'ACTIVE'
                      AND ST_CoveredBy(geom, area.boundary_geom)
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
              AND ST_IsValid(geom) AND ST_SRID(geom)=4326
              AND (CAST(#{farmId} AS bigint) IS NULL OR farm_id = #{farmId})
              AND EXISTS (
                    SELECT 1 FROM spatial_service_area area
                    WHERE area.area_code = #{serviceAreaCode}
                      AND area.status = 'ACTIVE'
                      AND ST_CoveredBy(geom, area.boundary_geom)
                  )
              AND ST_Intersects(
                    geom,
                    ST_SetSRID(ST_GeomFromGeoJSON(#{geoJson}), 4326)
                  )
            ORDER BY area DESC
            """)
    List<ScreenSoilFieldVO> selectFieldsByPolygon(@Param("farmId") Long farmId,
                                                  @Param("serviceAreaCode") String serviceAreaCode,
                                                  @Param("geoJson") String geoJson);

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
              AND ST_IsValid(geom) AND ST_SRID(geom)=4326
              AND (CAST(#{farmId} AS bigint) IS NULL OR farm_id = #{farmId})
              AND EXISTS (
                    SELECT 1 FROM spatial_service_area area
                    WHERE area.area_code = #{serviceAreaCode}
                      AND area.status = 'ACTIVE'
                      AND ST_CoveredBy(geom, area.boundary_geom)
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
            UPDATE tb_planting_plan
            SET selection_geom = ST_SetSRID(ST_GeomFromGeoJSON(#{geoJson}), 4326)
            WHERE id = #{planId}
            """)
    int updateSelectionGeom(@Param("planId") Long planId, @Param("geoJson") String geoJson);
}
