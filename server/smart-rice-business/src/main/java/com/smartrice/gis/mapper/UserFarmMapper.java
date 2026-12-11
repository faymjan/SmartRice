package com.smartrice.gis.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.smartrice.gis.models.domain.SysUserFarm;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

public interface UserFarmMapper extends BaseMapper<SysUserFarm> {
    @Select("SELECT farm_id FROM sys_user_farm WHERE user_id=#{userId} AND status='ACTIVE' ORDER BY farm_id")
    List<Long> selectActiveFarmIds(@Param("userId") Long userId);
}
