package com.smartrice.gis.mapper;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface FarmScopeAuditMapper {
    @Insert("""
            INSERT INTO busi_farm_scope_audit(id,principal_id,farm_id,action,resource_type,resource_id,outcome,detail)
            VALUES(#{id},#{principalId},#{farmId},#{action},#{resourceType},#{resourceId},#{outcome},#{detail})
            """)
    int insert(@Param("id") Long id, @Param("principalId") Long principalId,
               @Param("farmId") Long farmId, @Param("action") String action,
               @Param("resourceType") String resourceType, @Param("resourceId") String resourceId,
               @Param("outcome") String outcome, @Param("detail") String detail);
}
