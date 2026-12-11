package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.SamplingDataset;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

public interface SamplingDatasetMapper extends BaseMapper<SamplingDataset> {
    @Select("""
        SELECT * FROM sampling_datasets
        WHERE field_id=#{fieldId} AND status='ACTIVE' AND validation_status='VALID'
        ORDER BY sampling_date DESC, created_at DESC, id DESC
        """)
    List<SamplingDataset> selectAvailableByField(@Param("fieldId") Long fieldId);

    @Select("""
        SELECT * FROM sampling_datasets
        WHERE farm_id=#{farmId} AND status='ACTIVE' AND validation_status='VALID'
        ORDER BY sampling_date DESC, created_at DESC, id DESC
        """)
    List<SamplingDataset> selectAvailableByFarm(@Param("farmId") Long farmId);

    @Select("""
        SELECT * FROM sampling_datasets
        WHERE id=#{datasetId} AND field_id=#{fieldId}
          AND status='ACTIVE' AND validation_status='VALID'
        """)
    SamplingDataset selectActiveForField(@Param("datasetId") Long datasetId, @Param("fieldId") Long fieldId);

    @Select("""
        SELECT count(*) FROM tb_soil_nutrient
        WHERE sampling_dataset_id=#{datasetId} AND field_id=#{fieldId} AND binding_status='BOUND'
        """)
    long countBoundPoints(@Param("datasetId") Long datasetId, @Param("fieldId") Long fieldId);
}
