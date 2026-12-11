package com.smartrice.gis.service;

import com.smartrice.gis.models.bo.crs.CrsTransformBboxBO;
import com.smartrice.gis.models.vo.CrsTransformBboxVO;

public interface CrsTransformService {

    /**
     * 将包围盒从 sourceEpsg 转换到 targetEpsg（默认 4326）。
     */
    CrsTransformBboxVO transformBbox(CrsTransformBboxBO bo);
}
