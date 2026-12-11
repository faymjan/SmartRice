package com.smartrice.gis.web.business;

import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.farm.FarmAoiScopeBO;
import com.smartrice.gis.models.vo.FarmVO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.FarmScopedWmsProxyService;
import jakarta.annotation.Resource;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import jakarta.servlet.http.HttpServletRequest;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@RestController
@RequestMapping("/business/farms")
public class FarmScopeController {
    @Resource private FarmScopeService farmScopeService;
    @Resource private FarmScopedWmsProxyService farmScopedWmsProxyService;

    @GetMapping
    public Result<List<FarmVO>> listAuthorized() {
        return Result.success(farmScopeService.listAuthorizedFarms());
    }

    @GetMapping("/{farmId}")
    public Result<FarmVO> getAuthorized(@PathVariable Long farmId) {
        return Result.success(farmScopeService.requireAuthorizedFarm(farmId));
    }

    @PostMapping("/aoi/classify")
    public Result<SpatialScopeResultVO> classify(@Valid @RequestBody FarmAoiScopeBO bo) {
        return Result.success(farmScopeService.classifyAoi(bo));
    }

    @GetMapping("/map/wms")
    public ResponseEntity<byte[]> proxyFarmWms(HttpServletRequest request) {
        Map<String, String> params = new LinkedHashMap<>();
        request.getParameterMap().forEach((key, value) -> {
            if (value != null && value.length > 0) params.put(key, value[0]);
        });
        FarmScopedWmsProxyService.WmsResponse response = farmScopedWmsProxyService.proxyFarmLayer(params);
        return ResponseEntity.status(response.status())
                .header(HttpHeaders.CONTENT_TYPE, response.contentType())
                .header(HttpHeaders.CACHE_CONTROL, "private, max-age=30")
                .body(response.body());
    }

    /**
     * Exposes only the active Farm's explicitly registered WMS layer names.
     * An empty response is intentional and lets local clients fail closed
     * without asking the WMS proxy for unregistered legacy layers.
     */
    @GetMapping("/map/wms/available-layers")
    public Result<List<String>> listAvailableFarmWmsLayers() {
        List<String> layers = new ArrayList<>(farmScopedWmsProxyService.listAvailableFarmLayerNames());
        Collections.sort(layers);
        return Result.success(layers);
    }
}
