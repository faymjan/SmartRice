package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.SoilFieldSamplingBinding;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface SoilFieldSamplingBindingMapper extends BaseMapper<SoilFieldSamplingBinding> {
    @Select("""
        SELECT * FROM soil_field_sampling_binding
        WHERE field_id=#{fieldId} AND status='ACTIVE'
        """)
    SoilFieldSamplingBinding selectActiveByField(@Param("fieldId") Long fieldId);

    @Update("""
        UPDATE soil_field_sampling_binding
        SET status='INACTIVE', unbound_at=CURRENT_TIMESTAMP,
            replaced_by_binding_id=#{replacementId}
        WHERE field_id=#{fieldId} AND status='ACTIVE'
        """)
    int deactivateCurrent(@Param("fieldId") Long fieldId, @Param("replacementId") Long replacementId);

    @Update("UPDATE soil_field_sampling_binding SET replaced_by_binding_id=#{replacementId} WHERE id=#{bindingId}")
    int linkReplacement(@Param("bindingId") Long bindingId, @Param("replacementId") Long replacementId);
}
