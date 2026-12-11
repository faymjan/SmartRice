package com.smartrice.gis.models.bo.prescription;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;
import java.util.Map;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionTaskBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    @NotBlank(message = "任务名称不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    @Size(max = 128, message = "任务名称长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String taskName;

    @Size(max = 512, message = "任务描述长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String taskDesc;

    @NotBlank(message = "算法模式不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private String algorithmMode;

    /** 选中田块，用于 AOI 聚合（可选） */
    private List<Long> fieldIds;

    /** AOI GeoJSON（Polygon 或 FeatureCollection），卫星模式必填 */
    private String aoiGeojson;

    @NotNull(message = "业务参数不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private Map<String, Object> inputParams;

    @Size(max = 512, message = "备注长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;

    /** 保存后是否自动执行处方生成（仅 create/update 请求体有效，不落库） */
    private Boolean autoExecute;
}
