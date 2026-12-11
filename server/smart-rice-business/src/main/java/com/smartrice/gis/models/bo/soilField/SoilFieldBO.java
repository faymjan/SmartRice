package com.smartrice.gis.models.bo.soilField;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilFieldBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    private String geom;

    @Size(max = 255, message = "田块编码长度不能超过255", groups = {CreateGroup.class, UpdateGroup.class})
    private String code;

    @Size(max = 255, message = "田块名称长度不能超过255", groups = {CreateGroup.class, UpdateGroup.class})
    private String name;

    @Size(max = 255, message = "备注长度不能超过255", groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;

    @Size(max = 255, message = "创建人长度不能超过255", groups = {CreateGroup.class, UpdateGroup.class})
    private String createBy;

    @Size(max = 255, message = "更新人长度不能超过255", groups = {CreateGroup.class, UpdateGroup.class})
    private String updateBy;

    @Size(max = 512, message = "作物类型长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String cropType;

    @NotNull(message = "农场不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private Long farmId;

    /** 创建时可选：土壤采样点（通过经纬度 + 田块 geom 空间关联） */
    private List<SoilNutrientBO> nutrientList;
    private Boolean testOnly;
    private String testRunId;
}
