package com.smartrice.gis.models.bo.growthStageTemplate;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

import java.io.Serializable;

@Data
public class GrowthStageTemplateBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    @NotBlank(message = "模板键不能为空", groups = CreateGroup.class)
    @Size(max = 64, groups = {CreateGroup.class, UpdateGroup.class})
    private String templateKey;

    @NotBlank(message = "模板名称不能为空", groups = CreateGroup.class)
    @Size(max = 128, groups = {CreateGroup.class, UpdateGroup.class})
    private String templateName;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String cropType;

    private Integer isDefault;
    private Integer isEnabled;

    @Size(max = 32, groups = {CreateGroup.class, UpdateGroup.class})
    private String currentStageCode;

    /** JSON 数组字符串，与 stages 字段入库 */
    private String stages;

    @Size(max = 512, groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;
}
