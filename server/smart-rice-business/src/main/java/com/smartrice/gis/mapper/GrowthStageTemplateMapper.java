package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbGrowthStageTemplate;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface GrowthStageTemplateMapper extends BaseMapper<TbGrowthStageTemplate> {

    @Select("""
            SELECT *
            FROM tb_growth_stage_template
            WHERE is_enabled = 1
              AND is_default = 1
              AND (#{cropType} IS NULL OR crop_type = #{cropType})
            ORDER BY update_time DESC NULLS LAST, id DESC
            LIMIT 1
            """)
    TbGrowthStageTemplate selectDefaultEnabled(@Param("cropType") String cropType);
}
