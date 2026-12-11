package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.domain.TbSoilField;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.SoilFieldVO;
import com.smartrice.gis.models.vo.SoilNutrientVO;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;

public interface SoilFieldMapper extends BaseMapper<TbSoilField> {

    /** Canonical ascending identity order, scoped to the farm; display only. */
    @Select("""
        SELECT display_sequence FROM (
          SELECT id,row_number() OVER (ORDER BY id) display_sequence
          FROM tb_soil_field WHERE test_only=false AND farm_id=(SELECT farm_id FROM tb_soil_field WHERE id=#{fieldId})
        ) ordered_fields WHERE id=#{fieldId}
        """)
    Long selectDisplaySequence(@Param("fieldId") Long fieldId);

    /**
     * 插入田块基础字段（不含 geom，避免 varchar 写入 geometry 列）。
     */
    @Insert("""
            INSERT INTO tb_soil_field (id, code, name, create_time, update_time, remark, create_by, update_by, crop_type, area,
                                       farm_id, scope_status, test_only, test_run_id)
            VALUES (#{id}, #{code}, #{name}, #{createTime}, #{updateTime}, #{remark}, #{createBy}, #{updateBy},
                    COALESCE(#{cropType}, '1'), COALESCE(#{area}, 0), #{farmId}, #{scopeStatus},
                    COALESCE(#{testOnly}, false), #{testRunId})
            """)
    int insertWithoutGeom(TbSoilField entity);

    /**
     * 写入/更新田块几何（GeoJSON Geometry 字符串 → EPSG:4326 geometry）。
     */
    @Update("""
            UPDATE tb_soil_field
            SET geom = ST_SetSRID(ST_GeomFromGeoJSON(#{geom}), 4326),
                update_time = CURRENT_TIMESTAMP
            WHERE id = #{id}
            """)
    int updateGeom(@Param("id") Long id, @Param("geom") String geom);

    /**
     * 清空田块几何与面积。
     */
    @Update("""
            UPDATE tb_soil_field
            SET geom = NULL,
                area = 0,
                update_time = CURRENT_TIMESTAMP
            WHERE id = #{id}
            """)
    int clearGeom(@Param("id") Long id);

    /**
     * 汇总正式业务田块已持久化的业务面积。面积口径独立于几何当前是否可定位。
     */
    @Select("SELECT SUM(area) FROM tb_soil_field WHERE test_only=false AND farm_id=#{farmId}")
    Double getSoilFieldSumArea(@Param("farmId") Long farmId);

    @Select("""
            SELECT count(*)
            FROM tb_soil_field
            WHERE test_only=false AND farm_id=#{farmId}
              AND scope_status='VALID'
              AND geom IS NOT NULL AND NOT ST_IsEmpty(geom)
              AND ST_IsValid(geom) AND ST_SRID(geom)=4326
            """)
    Long countLocatableFields(@Param("farmId") Long farmId);

    @Select("""
            SELECT count(*)
            FROM tb_soil_field
            WHERE test_only=false AND farm_id=#{farmId}
              AND area IS NOT NULL AND area>0
            """)
    Long countFieldsWithBusinessArea(@Param("farmId") Long farmId);

    @Select("""
            SELECT id,
                   ST_AsGeoJSON(geom) AS geom,
                   code,
                   (SELECT count(*) FROM tb_soil_field ordered WHERE ordered.farm_id=tb_soil_field.farm_id AND ordered.test_only=false AND ordered.id<=tb_soil_field.id) AS displaySequence,
                   name,
                   create_time AS createTime,
                   update_time AS updateTime,
                   remark,
                   create_by AS createBy,
                   update_by AS updateBy,
                   crop_type AS cropType,
                   area,
                   farm_id AS farmId,
                   scope_status AS scopeStatus,
                   test_only AS testOnly,
                   test_run_id AS testRunId
            FROM tb_soil_field
            WHERE id = #{id}
            """)
    SoilFieldVO selectDetailById(Long id);

    @Select("""
            SELECT sn.id,
                   sn.raw_no AS rawNo,
                   sn.admin_code_no AS adminCodeNo,
                   sn.longitude,
                   sn.latitude,
                   sn.ph,
                   sn.organic_matter_g_kg AS organicMatterGKg,
                   sn.alkali_n_mg_kg AS alkaliNMgKg,
                   sn.available_k_mg_kg AS availableKMgKg,
                   sn.available_p_mg_kg AS availablePMgKg,
                   sn.total_n_g_kg AS totalNGKg,
                   sn.total_k_g_kg AS totalKGKg,
                   sn.total_p_g_kg AS totalPGKg,
                   sn.tx,
                   sn.ty,
                   sn.create_by AS createBy,
                   sn.create_time AS createTime,
                   sn.update_by AS updateBy,
                   sn.update_time AS updateTime,
                   sn.remark,
                   primary_binding.assignment_type AS assignmentType,
                   primary_binding.assignment_policy AS assignmentPolicy,
                   primary_binding.original_containing_field_id AS originalContainingFieldId,
                   primary_binding.original_bound_field_id AS originalBoundFieldId,
                   primary_binding.distance_m AS assignmentDistanceM,
                   source.source_reference AS sourceReference,
                   source.source_sha256 AS sourceSha256,
                   source.source_row AS sourceRow,
                   (primary_binding.sample_point_id IS NOT NULL) AS primarySample
            FROM tb_soil_nutrient sn
            LEFT JOIN soil_field_primary_sample primary_binding
              ON primary_binding.sample_point_id=sn.id AND primary_binding.field_id=#{fieldId}
            LEFT JOIN soil_primary_sample_source source ON source.sample_point_id=primary_binding.sample_point_id
            LEFT JOIN soil_field_sampling_binding binding
              ON binding.field_id = sn.field_id
             AND binding.sampling_dataset_id = sn.sampling_dataset_id
             AND binding.status = 'ACTIVE'
            LEFT JOIN sampling_datasets dataset
              ON dataset.id = sn.sampling_dataset_id
             AND dataset.field_id = sn.field_id
             AND dataset.status = 'ACTIVE'
             AND dataset.validation_status = 'VALID'
            WHERE primary_binding.field_id IS NOT NULL
               OR (sn.field_id = #{fieldId} AND sn.binding_status = 'BOUND'
                   AND binding.id IS NOT NULL AND dataset.id IS NOT NULL
                   AND NOT EXISTS (SELECT 1 FROM soil_field_primary_sample p WHERE p.field_id=#{fieldId}))
            ORDER BY sn.raw_no ASC, sn.id ASC
            """)
    List<SoilNutrientVO> selectNutrientListByFieldId(@Param("fieldId") Long fieldId);

    @Update("""
            UPDATE tb_soil_field
            SET area = CASE
                           WHEN geom IS NULL OR ST_IsEmpty(geom) THEN 0
                           ELSE COALESCE(ST_Area(ST_Transform(ST_MakeValid(geom), 4549)), 0)
                       END
            WHERE id = #{id}
            """)
    int refreshAreaById(Long id);

    @Select("""
            <script>
            SELECT id,
                   ST_AsGeoJSON(geom) AS geom,
                   code,
                   (SELECT count(*) FROM tb_soil_field ordered WHERE ordered.farm_id=tb_soil_field.farm_id AND ordered.test_only=false AND tb_soil_field.id>=ordered.id) AS displaySequence,
                   name,
                   crop_type AS cropType,
                   area::text AS area
            FROM tb_soil_field
            <where>
                AND test_only = false
                AND scope_status = 'VALID'
                AND farm_id = #{query.farmId}
                AND geom IS NOT NULL
                AND NOT ST_IsEmpty(geom)
                AND ST_IsValid(geom)
                AND ST_SRID(geom) = 4326
                <if test="query != null">
                    <if test="query.code != null and query.code != ''">
                        AND code LIKE CONCAT('%', #{query.code}, '%')
                    </if>
                    <if test="query.name != null and query.name != ''">
                        AND name LIKE CONCAT('%', #{query.name}, '%')
                    </if>
                    <if test="query.cropType != null and query.cropType != ''">
                        AND crop_type = #{query.cropType}
                    </if>
                    <if test="query.minArea != null">
                        AND area <![CDATA[ >= ]]> #{query.minArea}
                    </if>
                    <if test="query.maxArea != null">
                        AND area <![CDATA[ <= ]]> #{query.maxArea}
                    </if>
                </if>
            </where>
            ORDER BY create_time DESC
            </script>
            """)
    List<ScreenSoilFieldVO> selectScreenFieldList(@Param("query") SoilFieldQuery query);
}
