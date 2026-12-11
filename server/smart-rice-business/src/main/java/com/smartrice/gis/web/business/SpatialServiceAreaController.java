package com.smartrice.gis.web.business;

import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.servicearea.ServiceAreaAoiScopeBO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.SpatialServiceAreaService;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/business/service-area")
public class SpatialServiceAreaController {
    @Resource private SpatialServiceAreaService service;

    @GetMapping("/current")
    public Result<SpatialServiceAreaVO> current() {
        return Result.success(service.requireAuthoritativeArea());
    }

    @PostMapping("/scope/aoi")
    public Result<SpatialScopeResultVO> classify(@Valid @RequestBody ServiceAreaAoiScopeBO bo) {
        return Result.success(service.classify(bo.getGeojson(), Boolean.TRUE.equals(bo.getClipConfirmed())));
    }
}
