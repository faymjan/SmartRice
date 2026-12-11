package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class WmsServiceVO implements Serializable {
    private Long id;
    private Long parentId;
    private Integer nodeType;
    private String name;
    private String styleName;
    private String serviceParams;
    private String geoserverWorkspace;
    private String geoserverLayerName;
    private String geoserverWmsUrl;
    private Integer geoserverWmsMaxZoom;
    private Integer geoserverWmsMinZoom;
    private String otherParams;
    private Integer status;
    private Integer sort;
    private String remark;
    private Date createTime;
    private String createBy;
    private Date updateTime;
    private String updateBy;
}
