package com.smartrice.gis.service.impl;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SpatialServiceAreaMapper;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.SpatialServiceAreaService;
import jakarta.annotation.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

@Service
public class SpatialServiceAreaServiceImpl implements SpatialServiceAreaService {
    @Value("${smart-rice.service-area.code:}")
    private String configuredCode;

    @Resource private SpatialServiceAreaMapper mapper;

    @Override
    public String code() {
        if (!StringUtils.hasText(configuredCode)) {
            throw new BusinessException(503, "SMART_SERVICE_AREA_CODE 未配置");
        }
        return configuredCode.trim().toUpperCase();
    }

    @Override
    public SpatialServiceAreaVO requireAuthoritativeArea() {
        SpatialServiceAreaVO area = mapper.selectActiveByCode(code());
        if (area == null || !Boolean.TRUE.equals(mapper.isBoundaryEligible(code()))) {
            throw new BusinessException(503, "上海市权威服务范围尚未就绪");
        }
        return area;
    }

    @Override
    public SpatialScopeResultVO classify(String geojson, boolean clipConfirmed) {
        SpatialServiceAreaVO area = requireAuthoritativeArea();
        if (!StringUtils.hasText(geojson)) {
            return new SpatialScopeResultVO("UNKNOWN", false, false, null, "GEOMETRY_REQUIRED");
        }
        String classification;
        try {
            classification = mapper.classifyGeoJson(area.getAreaCode(), geojson);
        } catch (Exception ignored) {
            classification = "UNKNOWN";
        }
        if (!StringUtils.hasText(classification)) classification = "UNKNOWN";
        if ("WITHIN".equals(classification)) {
            return new SpatialScopeResultVO("WITHIN", true, false, geojson, null);
        }
        if ("PARTIAL_OVERLAP".equals(classification)) {
            if (clipConfirmed) {
                String clipped = mapper.clipGeoJson(area.getAreaCode(), geojson);
                if (!StringUtils.hasText(clipped)) {
                    return new SpatialScopeResultVO("UNKNOWN", false, false, null, "SERVICE_AREA_CLIP_FAILED");
                }
                return new SpatialScopeResultVO("WITHIN", true, false, clipped,
                        "EXPLICIT_SERVICE_AREA_CLIP_APPLIED");
            }
            return new SpatialScopeResultVO(classification, false, true, null,
                    "范围部分超出上海市；需明确确认按上海市服务范围裁剪");
        }
        return new SpatialScopeResultVO(classification, false, false, null,
                "OUTSIDE".equals(classification) ? "范围完全位于上海市服务范围之外" : "CRS 或几何无效");
    }

    @Override
    public String requireWithinOrExplicitClip(String geojson, boolean clipConfirmed) {
        if (!StringUtils.hasText(geojson)) return null;
        SpatialScopeResultVO result = classify(geojson, clipConfirmed);
        if (!Boolean.TRUE.equals(result.getEligible())) throw new BusinessException(422, result.getReason());
        return result.getScopedGeojson();
    }

    @Override
    public void requireFieldWithin(Long fieldId) {
        requireAuthoritativeArea();
        if (fieldId == null || !Boolean.TRUE.equals(mapper.isFieldWithin(code(), fieldId))) {
            throw new BusinessException(422, "田块缺少有效位置或不在上海市服务范围内");
        }
    }
}
