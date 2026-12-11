package com.smartrice.gis.models.bo.wmsService;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class WmsServiceBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    private Long parentId;

    @NotNull(message = "节点类型不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private Integer nodeType;

    @Size(max = 128, message = "名称长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String name;

    @Size(max = 128, message = "样式名称长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String styleName;

    private String serviceParams;

    @Size(max = 128, message = "工作区长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String geoserverWorkspace;

    @Size(max = 128, message = "图层名称长度不能超过128", groups = {CreateGroup.class, UpdateGroup.class})
    private String geoserverLayerName;

    @Size(max = 512, message = "WMS地址长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String geoserverWmsUrl;

    private Integer geoserverWmsMaxZoom;
    private Integer geoserverWmsMinZoom;
    private String otherParams;
    private Integer status;
    private Integer sort;

    @Size(max = 500, message = "备注长度不能超过500", groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;

    @NotNull(message = "创建人不能为空", groups = CreateGroup.class)
    private String createBy;

    @NotNull(message = "更新人不能为空", groups = {CreateGroup.class, UpdateGroup.class})
    private String updateBy;
}
