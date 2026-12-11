package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.TbPrescriptionTaskField;
import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Param;

public interface PrescriptionTaskFieldMapper extends BaseMapper<TbPrescriptionTaskField> {

    @Delete("DELETE FROM busi_prescription_task_field WHERE task_id = #{taskId}")
    int deleteByTaskId(@Param("taskId") Long taskId);
}
