package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbPlantingPlanField;
import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Param;

public interface PlantingPlanFieldMapper extends BaseMapper<TbPlantingPlanField> {

    @Delete("DELETE FROM tb_planting_plan_field WHERE plan_id = #{planId}")
    int deleteByPlanId(@Param("planId") Long planId);
}
