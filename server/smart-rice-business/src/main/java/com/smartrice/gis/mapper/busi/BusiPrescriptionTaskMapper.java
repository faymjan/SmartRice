package com.smartrice.gis.mapper.busi;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

@Mapper
public interface BusiPrescriptionTaskMapper extends BaseMapper<BusiPrescriptionTask> {
    @Select("SELECT id FROM public.busi_prescription_task WHERE id = #{id} FOR UPDATE")
    @Options(useCache = false, flushCache = Options.FlushCachePolicy.TRUE)
    Long lockForCogRegistration(@Param("id") Long id);

    @Update("""
            UPDATE public.busi_prescription_task
            SET cog_transfer = CAST(#{json} AS jsonb), update_time = CURRENT_TIMESTAMP
            WHERE id = #{id}
              AND cog_transfer->>'cogTaskId' IS NOT DISTINCT FROM CAST(#{expectedCogTaskId} AS text)
              AND COALESCE(cog_transfer->>'sourceFingerprint', '') = COALESCE(#{expectedSourceFingerprint}, '')
            """)
    int updateCogIfCurrent(@Param("id") Long id,
                           @Param("expectedCogTaskId") String expectedCogTaskId,
                           @Param("expectedSourceFingerprint") String expectedSourceFingerprint,
                           @Param("json") String json);
}
