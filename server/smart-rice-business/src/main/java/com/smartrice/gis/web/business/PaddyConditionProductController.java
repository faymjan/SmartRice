package com.smartrice.gis.web.business;

import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.vo.PaddyConditionCatalogVO;
import com.smartrice.gis.models.vo.PaddyConditionProductVO;
import com.smartrice.gis.service.PaddyConditionProductRegistryService;
import jakarta.annotation.Resource;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import jakarta.servlet.http.HttpServletRequest;

import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import com.smartrice.gis.service.FarmScopedWmsProxyService;

@RestController
@RequestMapping("/business/paddy-condition")
public class PaddyConditionProductController {
    @Resource private PaddyConditionProductRegistryService registryService;
    @Resource private FarmScopedWmsProxyService wmsProxyService;

    @GetMapping("/catalog")
    public Result<PaddyConditionCatalogVO> getCatalog(@RequestParam int year) {
        return Result.success(registryService.getCatalog(year));
    }

    @GetMapping("/catalog/years")
    public Result<List<Integer>> listCatalogYears() {
        return Result.success(registryService.listSupportedYears());
    }

    /** Compatibility route; callers must still select a year explicitly. */
    @GetMapping("/products")
    public Result<List<PaddyConditionProductVO>> listProducts(@RequestParam int year) {
        return Result.success(registryService.getCatalog(year).getProducts());
    }

    @GetMapping("/wms")
    public ResponseEntity<byte[]> proxyProductWms(HttpServletRequest request) {
        Map<String, String> params = new LinkedHashMap<>();
        request.getParameterMap().forEach((key, value) -> {
            if (value != null && value.length > 0) params.put(key, value[0]);
        });
        FarmScopedWmsProxyService.WmsResponse response = wmsProxyService.proxyRegisteredProductLayer(
                params, registryService.listAvailableLayerNames());
        return ResponseEntity.status(response.status())
                .header(HttpHeaders.CONTENT_TYPE, response.contentType())
                .header(HttpHeaders.CACHE_CONTROL, "private, max-age=30")
                .body(response.body());
    }
}
