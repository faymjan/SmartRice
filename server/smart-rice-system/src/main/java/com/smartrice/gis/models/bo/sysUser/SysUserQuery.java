package com.smartrice.gis.models.bo.sysUser;

import com.smartrice.gis.common.request.BasePageQuery;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@EqualsAndHashCode(callSuper = true)
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysUserQuery extends BasePageQuery implements Serializable {
    private String userAccount;
    private String userName;
    private String email;
    private String userRole;
    private String status;
}
