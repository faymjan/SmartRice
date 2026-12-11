package com.smartrice.gis.mapper;

import com.smartrice.gis.models.vo.SoilSampleValueVO;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.math.BigDecimal;
import java.util.List;

public interface CultivationSoilMapper {
    @Select("""
            WITH f AS (SELECT geom, ST_Centroid(geom) center FROM tb_soil_field WHERE id=#{fieldId}),
            s AS (
              SELECT n.id,
                     n.longitude::double precision longitude,
                     n.latitude::double precision latitude,
                     CASE #{variable}
                       WHEN 'organic_matter_g_per_kg' THEN n.organic_matter_g_kg
                       WHEN 'total_n_g_per_kg' THEN n.total_n_g_kg
                     END::double precision value,
                     CASE #{variable}
                       WHEN 'organic_matter_g_per_kg' THEN 'g/kg'
                       WHEN 'total_n_g_per_kg' THEN 'g/kg'
                     END unit,
                     ST_SetSRID(ST_MakePoint(n.longitude,n.latitude),4326) point
              FROM tb_soil_nutrient n
              JOIN sampling_datasets d
                ON d.id=n.sampling_dataset_id AND d.field_id=n.field_id
              WHERE n.sampling_dataset_id=#{datasetId}
                AND n.field_id=#{fieldId}
                AND n.binding_status='BOUND'
                AND d.status='ACTIVE' AND d.validation_status='VALID'
                AND n.longitude IS NOT NULL AND n.latitude IS NOT NULL
            )
            SELECT s.id AS sampleId, s.longitude, s.latitude, s.value, s.unit,
                   ST_Distance(f.center::geography,s.point::geography) AS distanceM,
                   ST_Covers(f.geom,s.point) AS insideField
            FROM s CROSS JOIN f
            WHERE s.value IS NOT NULL AND s.value>0
            ORDER BY insideField DESC, distanceM, sampleId
            """)
    List<SoilSampleValueVO> selectSamples(@Param("fieldId") Long fieldId,
                                         @Param("datasetId") Long datasetId,
                                         @Param("variable") String variable);

    @Select("""
            SELECT md5(string_agg(
              concat_ws(':',id,longitude,latitude,organic_matter_g_kg,total_n_g_kg),
              '|' ORDER BY id))
            FROM tb_soil_nutrient
            WHERE sampling_dataset_id=#{datasetId} AND field_id=#{fieldId}
              AND binding_status='BOUND'
            """)
    String datasetHash(@Param("datasetId") Long datasetId, @Param("fieldId") Long fieldId);

    @Insert("""
            INSERT INTO cultivation_soil_value_provenance(
              id,field_id,soil_variable,value,unit,value_source,source_test_id,
              interpolation_method,method_params,source_sample_ids,source_sample_count,
              nearest_distance_m,max_used_distance_m,dataset_hash,generated_at)
            VALUES(#{id},#{fieldId},#{variable},#{value},#{unit},#{valueSource},#{sourceTestId},
              #{method},CAST(#{methodParams} AS jsonb),CAST(#{sampleIds} AS jsonb),#{sampleCount},
              #{nearestDistanceM},#{maxUsedDistanceM},#{datasetHash},CURRENT_TIMESTAMP)
            """)
    int insertProvenance(@Param("id") Long id, @Param("fieldId") Long fieldId,
                         @Param("variable") String variable, @Param("value") BigDecimal value,
                         @Param("unit") String unit, @Param("valueSource") String valueSource,
                         @Param("sourceTestId") Long sourceTestId, @Param("method") String method,
                         @Param("methodParams") String methodParams, @Param("sampleIds") String sampleIds,
                         @Param("sampleCount") Integer sampleCount,
                         @Param("nearestDistanceM") BigDecimal nearestDistanceM,
                         @Param("maxUsedDistanceM") BigDecimal maxUsedDistanceM,
                         @Param("datasetHash") String datasetHash);
}
