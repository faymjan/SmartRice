package com.smartrice.gis.mapper.busi;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.busi.BusiTaskCleanupJob;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;

@Mapper
public interface BusiTaskCleanupJobMapper extends BaseMapper<BusiTaskCleanupJob> {

    @Select("""
            SELECT id FROM busi_task_cleanup_job
            WHERE status = 'pending'
            ORDER BY created_time ASC
            LIMIT #{limit}
            FOR UPDATE SKIP LOCKED
            """)
    List<Long> selectPendingIdsForUpdate(@Param("limit") int limit);

    @Update("""
            UPDATE busi_task_cleanup_job
            SET status = 'running',
                attempt = attempt + 1,
                started_time = CURRENT_TIMESTAMP,
                updated_time = CURRENT_TIMESTAMP,
                last_error = ''
            WHERE id = #{id} AND status = 'pending'
            """)
    int claimPendingById(@Param("id") Long id);
}
