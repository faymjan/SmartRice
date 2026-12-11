package com.smartrice.gis.models.vo;

import lombok.Data;

@Data
public class FarmVO {
    private Long id;
    private String farmCode;
    private String farmName;
    private String locationName;
    private String identitySource;
    private String boundaryGeojson;
    private String boundaryStatus;
    private Long boundaryVersion;
    private String boundaryHash;
    private String status;
}
