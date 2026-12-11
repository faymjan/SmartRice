package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.sysUser.SysUserBO;
import com.smartrice.gis.models.bo.sysUser.SysUserQuery;
import com.smartrice.gis.models.domain.SysUser;
import com.smartrice.gis.models.vo.SysUserVO;

import java.util.List;

public interface SysUserService extends IService<SysUser>, IBaseService<SysUser, SysUserVO> {
    void createUser(SysUserBO bo);

    void updateUser(SysUserBO bo);

    /**
     * 管理员修改指定用户密码（前端传 RSA 密文；后端解密后 BCrypt 入库）
     */
    void updatePassword(Long userId, String encryptedNewPassword, String encryptedConfirmPassword);

    List<SysUserVO> listAllWithCondition(SysUserQuery query);

    PageResult<SysUserVO> listByPage(SysUserQuery query);
}
