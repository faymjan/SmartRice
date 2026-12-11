package com.smartrice.gis.web.business;

import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.crs.CrsTransformBboxBO;
import com.smartrice.gis.models.vo.CrsTransformBboxVO;
import com.smartrice.gis.service.CrsTransformService;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 坐标系转换（PostGIS）。独立于处方/田块业务，供前端等调用。
 * <p>
 * 鉴权走统一 Sa-Token / 拦截器，勿在 Web Worker 中直接请求。
 */
@Validated
@RestController
@RequestMapping("/business/crs")
public class CrsTransformController {

    @Resource
    private CrsTransformService crsTransformService;

    /**
     * 包围盒转换：sourceEpsg 下的 [minX,minY,maxX,maxY] → targetEpsg（默认 4326）外接矩形。
     */
    @PostMapping("/transform-bbox")
    public Result<CrsTransformBboxVO> transformBbox(@Valid @RequestBody CrsTransformBboxBO bo) {
        return Result.success(crsTransformService.transformBbox(bo));
    }
}
