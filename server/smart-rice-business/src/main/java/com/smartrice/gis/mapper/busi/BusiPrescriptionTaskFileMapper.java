package com.smartrice.gis.mapper.busi;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface BusiPrescriptionTaskFileMapper extends BaseMapper<BusiPrescriptionTaskFile> {

    /**
     * A UAV input is eligible only when its already-inspected footprint has a
     * non-zero spatial intersection with at least one selected, valid Field of
     * the persisted task Farm.  This is a boolean intersection gate; it does
     * not introduce a coverage percentage or derive a Farm boundary.
     */
    @Select("""
            SELECT count(*)
            FROM busi_prescription_task_file image
            WHERE image.task_id=#{taskId}
              AND image.file_role LIKE 'image%'
              AND (
                    image.footprint_geojson IS NULL
                    OR NOT EXISTS (
                        SELECT 1
                        FROM busi_prescription_task_field tf
                        JOIN tb_soil_field sf ON sf.id=tf.field_id
                        WHERE tf.task_id=image.task_id
                          AND sf.farm_id=#{farmId}
                          AND sf.test_only=false
                          AND sf.scope_status='VALID'
                          AND sf.geom IS NOT NULL
                          AND ST_IsValid(sf.geom)
                          AND ST_SRID(sf.geom)=4326
                          AND ST_Intersects(
                                sf.geom,
                                ST_SetSRID(ST_GeomFromGeoJSON(image.footprint_geojson::text), 4326)
                              )
                    )
                  )
            """)
    long countImagesWithoutSelectedFieldIntersection(@Param("taskId") Long taskId, @Param("farmId") Long farmId);

    /**
     * The persisted task AOI remains execution scope, never a Farm boundary.
     * Every UAV input must intersect it before any canonical command is sent.
     */
    @Select("""
            SELECT count(*)
            FROM busi_prescription_task_file image
            JOIN busi_prescription_task task ON task.id=image.task_id
            WHERE image.task_id=#{taskId}
              AND image.file_role LIKE 'image%'
              AND (
                    task.aoi_geojson IS NULL
                    OR image.footprint_geojson IS NULL
                    OR NOT ST_Intersects(
                        ST_SetSRID(ST_GeomFromGeoJSON(image.footprint_geojson::text), 4326),
                        ST_SetSRID(ST_GeomFromGeoJSON(task.aoi_geojson::text), 4326)
                    )
                  )
            """)
    long countImagesNotIntersectingTaskAoi(@Param("taskId") Long taskId);
}
