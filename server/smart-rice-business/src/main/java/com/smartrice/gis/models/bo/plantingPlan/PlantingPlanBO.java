package com.smartrice.gis.models.bo.plantingPlan;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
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
public class PlantingPlanBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    private Long farmId;

    @NotBlank(message = "方案名称不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    @Size(max = 128, message = "方案名称长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String planName;

    @Size(max = 512, message = "方案描述长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String planDesc;

    @NotEmpty(message = "请至少选择一个田块", groups = {CreateGroup.class, UpdateGroup.class})
    private List<Long> fieldIds;

    /** Explicit Field -> sampling dataset selection. Missing entries use only a persisted current binding. */
    private Map<Long, Long> samplingDatasetBindings;

    /** GeoJSON Polygon，框选范围（可选） */
    private String selectionGeom;

    @NotNull(message = "方案参数不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private Map<String, Object> inputParams;

    @Size(max = 512, message = "备注长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;

    /** 新建/更新时传入：true 表示保存后自动执行分析（当前仅预留，待 Python 分析服务接入） */
    private Boolean autoExecute;
    private Boolean clipConfirmed;
    private Boolean testOnly;
    private String testRunId;
}
