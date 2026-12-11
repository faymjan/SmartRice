package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.BusiFarm;
import com.smartrice.gis.models.vo.FarmVO;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;
import java.util.Map;

public interface FarmMapper extends BaseMapper<BusiFarm> {
    @Select("""
            SELECT f.id, f.farm_code AS farmCode,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '长江农场' ELSE f.farm_name END AS farmName,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '上海市崇明区' ELSE f.location_name END AS locationName,
                   f.identity_source AS identitySource,
                   ST_AsGeoJSON(f.boundary_geom) AS boundaryGeojson,
                   f.boundary_status AS boundaryStatus, f.boundary_version AS boundaryVersion,
                   f.boundary_hash AS boundaryHash, f.status
            FROM busi_farm f
            WHERE f.farm_code=#{farmCode} AND f.status='ACTIVE'
              AND (f.test_only=false OR #{allowTestFarm}=true)
            """)
    FarmVO selectActiveFarmByCode(@Param("farmCode") String farmCode,
                                  @Param("allowTestFarm") boolean allowTestFarm);

    @Select("""
            SELECT f.id, f.farm_code AS farmCode,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '长江农场' ELSE f.farm_name END AS farmName,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '上海市崇明区' ELSE f.location_name END AS locationName,
                   f.identity_source AS identitySource,
                   ST_AsGeoJSON(f.boundary_geom) AS boundaryGeojson,
                   f.boundary_status AS boundaryStatus, f.boundary_version AS boundaryVersion,
                   f.boundary_hash AS boundaryHash, f.status
            FROM busi_farm f
            JOIN sys_user_farm uf ON uf.farm_id=f.id AND uf.status='ACTIVE'
            WHERE uf.user_id=#{userId} AND f.status='ACTIVE'
            ORDER BY f.farm_name, f.id
            """)
    List<FarmVO> selectAuthorizedFarms(@Param("userId") Long userId);

    @Select("""
            SELECT f.id, f.farm_code AS farmCode,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '长江农场' ELSE f.farm_name END AS farmName,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '上海市崇明区' ELSE f.location_name END AS locationName,
                   f.identity_source AS identitySource,
                   ST_AsGeoJSON(f.boundary_geom) AS boundaryGeojson,
                   f.boundary_status AS boundaryStatus, f.boundary_version AS boundaryVersion,
                   f.boundary_hash AS boundaryHash, f.status
            FROM busi_farm f
            WHERE f.status='ACTIVE'
            ORDER BY f.farm_name, f.id
            """)
    List<FarmVO> selectAllActiveFarms();

    @Select("""
            SELECT f.id, f.farm_code AS farmCode,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '长江农场' ELSE f.farm_name END AS farmName,
                   CASE WHEN f.farm_code='GUANGMING_CHONGMING' THEN '上海市崇明区' ELSE f.location_name END AS locationName,
                   f.identity_source AS identitySource,
                   ST_AsGeoJSON(f.boundary_geom) AS boundaryGeojson,
                   f.boundary_status AS boundaryStatus, f.boundary_version AS boundaryVersion,
                   f.boundary_hash AS boundaryHash, f.status
            FROM busi_farm f
            JOIN sys_user_farm uf ON uf.farm_id=f.id AND uf.status='ACTIVE'
            WHERE uf.user_id=#{userId} AND f.id=#{farmId} AND f.status='ACTIVE'
            """)
    FarmVO selectAuthorizedFarm(@Param("userId") Long userId, @Param("farmId") Long farmId);

    @Select("""
            SELECT CASE WHEN boundary_status='VALID' AND boundary_geom IS NOT NULL
                         AND NOT ST_IsEmpty(boundary_geom) AND ST_IsValid(boundary_geom)
                         AND ST_SRID(boundary_geom)=4326
                         AND GeometryType(boundary_geom) IN ('POLYGON','MULTIPOLYGON')
                        THEN true ELSE false END
            FROM busi_farm WHERE id=#{farmId}
            """)
    Boolean isBoundaryEligible(@Param("farmId") Long farmId);

    @Select("SELECT boundary_hash FROM busi_farm WHERE id=#{farmId}")
    String selectBoundaryHash(@Param("farmId") Long farmId);

    @Select("SELECT boundary_version FROM busi_farm WHERE id=#{farmId}")
    Long selectBoundaryVersion(@Param("farmId") Long farmId);

    @Select("""
            SELECT f.boundary_version AS "boundaryVersion",
                   (SELECT count(*) FROM tb_soil_field x WHERE x.farm_id=f.id) AS "fieldCount",
                   (SELECT count(*) FROM busi_prescription_task x WHERE x.farm_id=f.id) AS "taskCount",
                   (SELECT count(*) FROM busi_prescription_task_file x WHERE x.farm_id=f.id) AS "artifactCount",
                   (SELECT count(*) FROM tb_wms_service x WHERE x.farm_id=f.id) AS "layerCount",
                   (SELECT count(*) FROM tb_planting_plan x WHERE x.farm_id=f.id) AS "plantingPlanCount"
            FROM busi_farm f WHERE f.id=#{farmId}
            """)
    Map<String, Object> selectBoundaryImpact(@Param("farmId") Long farmId);

    @Select("""
            SELECT CASE WHEN sf.farm_id=#{farmId} AND sf.scope_status='VALID'
                         AND sf.geom IS NOT NULL AND ST_IsValid(sf.geom)
                         AND ST_SRID(sf.geom)=4326
                         AND f.boundary_status='VALID' AND ST_IsValid(f.boundary_geom)
                         AND ST_CoveredBy(sf.geom, ST_Buffer(f.boundary_geom::geography,0.01)::geometry)
                        THEN true ELSE false END
            FROM tb_soil_field sf JOIN busi_farm f ON f.id=#{farmId}
            WHERE sf.id=#{fieldId}
            """)
    Boolean isFieldEligible(@Param("farmId") Long farmId, @Param("fieldId") Long fieldId);

    @Select("SELECT farm_id FROM tb_soil_field WHERE id=#{fieldId}")
    Long selectFieldFarmId(@Param("fieldId") Long fieldId);

    @Select("SELECT count(*)>0 FROM tb_soil_field WHERE id=#{fieldId}")
    Boolean fieldExists(@Param("fieldId") Long fieldId);

    @Select("SELECT farm_id FROM busi_prescription_task WHERE id=#{taskId}")
    Long selectTaskFarmId(@Param("taskId") Long taskId);

    @Select("SELECT owner_user_id FROM busi_prescription_task WHERE id=#{taskId}")
    Long selectTaskOwnerUserId(@Param("taskId") Long taskId);

    @Select("SELECT farm_id FROM tb_planting_plan WHERE id=#{planId}")
    Long selectPlantingPlanFarmId(@Param("planId") Long planId);

    @Select("SELECT owner_user_id FROM tb_planting_plan WHERE id=#{planId}")
    Long selectPlantingPlanOwnerUserId(@Param("planId") Long planId);

    @Select("""
            SELECT count(*) FROM tb_planting_plan_field pf
            LEFT JOIN tb_soil_field sf ON sf.id=pf.field_id
            LEFT JOIN busi_farm f ON f.id=#{farmId}
            WHERE pf.plan_id=#{planId}
              AND (sf.id IS NULL OR sf.farm_id IS DISTINCT FROM #{farmId} OR sf.scope_status<>'VALID'
                   OR sf.geom IS NULL OR NOT ST_IsValid(sf.geom)
                   OR f.boundary_status<>'VALID'
                   OR NOT ST_CoveredBy(sf.geom,ST_Buffer(f.boundary_geom::geography,0.01)::geometry))
            """)
    long countIneligiblePlanFields(@Param("planId") Long planId, @Param("farmId") Long farmId);

    @Select("""
            SELECT count(*) FROM busi_prescription_task_field tf
            LEFT JOIN tb_soil_field sf ON sf.id=tf.field_id
            LEFT JOIN busi_farm f ON f.id=#{farmId}
            WHERE tf.task_id=#{taskId}
              AND (sf.id IS NULL OR sf.farm_id IS DISTINCT FROM #{farmId} OR sf.scope_status<>'VALID'
                   OR sf.geom IS NULL OR NOT ST_IsValid(sf.geom)
                   OR f.boundary_status<>'VALID'
                   OR NOT ST_CoveredBy(sf.geom,ST_Buffer(f.boundary_geom::geography,0.01)::geometry))
            """)
    long countIneligibleTaskFields(@Param("taskId") Long taskId, @Param("farmId") Long farmId);

    /**
     * Persisted task-field invariant used only when an authoritative Farm
     * polygon is deliberately unresolved.  This never promotes Field geometry
     * into a Farm boundary; it preserves Farm membership and Field validity.
     */
    @Select("""
            SELECT count(*) FROM busi_prescription_task_field tf
            LEFT JOIN tb_soil_field sf ON sf.id=tf.field_id
            WHERE tf.task_id=#{taskId}
              AND (sf.id IS NULL OR sf.farm_id IS DISTINCT FROM #{farmId} OR sf.scope_status<>'VALID'
                   OR sf.geom IS NULL OR NOT ST_IsValid(sf.geom) OR ST_SRID(sf.geom)<>4326)
            """)
    long countTaskFieldsInvalidWithoutFarmBoundary(@Param("taskId") Long taskId, @Param("farmId") Long farmId);

    @Select("""
            SELECT count(*) FROM busi_prescription_task_file
            WHERE task_id=#{taskId} AND file_role LIKE 'image%'
              AND (farm_id IS DISTINCT FROM #{farmId}
                   OR scope_status NOT IN ('WITHIN','CLIPPED')
                   OR scoped_storage_path IS NULL OR scoped_storage_path='')
            """)
    long countIneligibleTaskFiles(@Param("taskId") Long taskId, @Param("farmId") Long farmId);

    @Select("""
            WITH g AS (
              SELECT ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326) geom
            ), f AS (SELECT boundary_geom FROM busi_farm WHERE id=#{farmId} AND boundary_status='VALID')
            SELECT CASE
              WHEN g.geom IS NULL OR ST_IsEmpty(g.geom) OR NOT ST_IsValid(g.geom) THEN 'UNKNOWN'
              WHEN ST_CoveredBy(g.geom,ST_Buffer(f.boundary_geom::geography,0.01)::geometry) THEN 'WITHIN'
              WHEN ST_Intersects(g.geom,f.boundary_geom) THEN 'PARTIAL_OVERLAP'
              ELSE 'OUTSIDE' END
            FROM g CROSS JOIN f
            """)
    String classifyGeoJson(@Param("farmId") Long farmId, @Param("geojson") String geojson);

    @Select("""
            WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326) geom),
                 f AS (SELECT boundary_geom FROM busi_farm WHERE id=#{farmId} AND boundary_status='VALID')
            SELECT ST_AsGeoJSON(ST_Multi(ST_CollectionExtract(ST_Intersection(g.geom,f.boundary_geom),3)))
            FROM g CROSS JOIN f
            """)
    String clipGeoJson(@Param("farmId") Long farmId, @Param("geojson") String geojson);

    @Insert("""
            INSERT INTO busi_farm(id,farm_code,farm_name,location_name,identity_source,
                                  boundary_status,boundary_version,status,test_only,
                                  create_time,update_time,create_by,remark)
            VALUES(#{id},#{farmCode},#{farmName},#{locationName},#{identitySource},'UNRESOLVED',0,#{status},false,
                   CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,#{createBy},#{remark})
            """)
    int insertWithoutBoundary(BusiFarm farm);

    @Update("""
            UPDATE busi_farm
            SET boundary_geom=ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326)),
                boundary_status=CASE WHEN ST_IsValid(ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326))
                                      AND NOT ST_IsEmpty(ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326))
                                      AND GeometryType(ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326)) IN ('POLYGON','MULTIPOLYGON')
                                     THEN 'VALID' ELSE 'INVALID' END,
                boundary_version=boundary_version+1,
                boundary_hash=md5(encode(ST_AsEWKB(ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(#{geojson}),4326))),'hex')),
                update_time=CURRENT_TIMESTAMP, update_by=#{updatedBy}
            WHERE id=#{farmId}
            """)
    int updateBoundary(@Param("farmId") Long farmId, @Param("geojson") String geojson,
                       @Param("updatedBy") String updatedBy);
}
