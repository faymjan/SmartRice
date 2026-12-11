package com.smartrice.gis.models.vo;

import lombok.Data;

@Data
public class SpatialServiceAreaVO {
    private Long id;
    private String areaCode;
    private String areaName;
    private String boundaryGeojson;
    private String crs;
    private String sourceProvider;
    private String sourceService;
    private String sourceAdminCode;
    private String sourceOriginalCrs;
    private String sourceServiceVersion;
    private String sourceRetrievedAt;
    private String sourcePayloadHash;
    private String boundarySource;
    private Long boundaryVersion;
    private String boundaryHash;
    private String boundaryStatus;
    private String status;
}
