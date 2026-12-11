package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.Date;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ScreenSoilFieldVO implements Serializable {
    //主键id
    private Long id;
    private String code;
    private Long displaySequence;
    //几何字段-geojson格式
    private String geom;
    //地块名称
    private String name;
    //作物类型
    private String cropType;
    //地块面积
    private String area;
}
