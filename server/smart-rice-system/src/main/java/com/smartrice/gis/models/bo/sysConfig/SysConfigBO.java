package com.smartrice.gis.models.bo.sysConfig;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysConfigBO implements Serializable {
    @NotNull(message = "参数主键不能为空", groups = UpdateGroup.class)
    private Long configId;

    @NotBlank(message = "参数名称不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    @Size(max = 100, message = "参数名称长度不能超过100", groups = {CreateGroup.class, UpdateGroup.class})
    private String configName;

    @NotBlank(message = "参数键名不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    @Size(max = 100, message = "参数键名长度不能超过100", groups = {CreateGroup.class, UpdateGroup.class})
    private String configKey;

    @NotBlank(message = "参数键值不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    @Size(max = 500, message = "参数键值长度不能超过500", groups = {CreateGroup.class, UpdateGroup.class})
    private String configValue;

    @Size(max = 1, message = "系统内置标记长度不能超过1", groups = {CreateGroup.class, UpdateGroup.class})
    private String configType;

    private String remark;
}
