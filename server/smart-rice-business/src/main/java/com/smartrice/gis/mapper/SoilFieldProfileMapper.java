package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface SoilFieldProfileMapper extends BaseMapper<TbSoilFieldProfile> {

    @Select("""
            SELECT *
            FROM tb_soil_field_profile
            WHERE field_id = #{fieldId}
              AND is_current = 1
              AND publish_status = 'published'
            ORDER BY update_time DESC NULLS LAST, id DESC
            LIMIT 1
            """)
    TbSoilFieldProfile selectCurrentPublishedByFieldId(@Param("fieldId") Long fieldId);
}
