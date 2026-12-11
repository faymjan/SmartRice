package com.smartrice.gis.service;

import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;

public interface SpatialServiceAreaService {
    SpatialServiceAreaVO requireAuthoritativeArea();
    SpatialScopeResultVO classify(String geojson, boolean clipConfirmed);
    String requireWithinOrExplicitClip(String geojson, boolean clipConfirmed);
    void requireFieldWithin(Long fieldId);
    String code();
}
