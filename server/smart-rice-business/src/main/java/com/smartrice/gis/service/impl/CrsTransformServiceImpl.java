package com.smartrice.gis.service.impl;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.CrsTransformMapper;
import com.smartrice.gis.models.bo.crs.CrsTransformBboxBO;
import com.smartrice.gis.models.vo.CrsTransformBboxVO;
import com.smartrice.gis.service.CrsTransformService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.Map;
import java.util.regex.Pattern;

@Slf4j
@Service
public class CrsTransformServiceImpl implements CrsTransformService {

    private static final int DEFAULT_TARGET_EPSG = 4326;

    /** 十进制浮点字符串（可选符号、小数、科学计数法） */
    private static final Pattern DECIMAL_PATTERN = Pattern.compile(
            "^[+-]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][+-]?\\d+)?$");

    @Resource
    private CrsTransformMapper crsTransformMapper;

    @Override
    public CrsTransformBboxVO transformBbox(CrsTransformBboxBO bo) {
        int sourceEpsg = requireValidEpsg(bo.getSourceEpsg(), "sourceEpsg");
        int targetEpsg = bo.getTargetEpsg() == null ? DEFAULT_TARGET_EPSG : requireValidEpsg(bo.getTargetEpsg(), "targetEpsg");

        String minX = requireDecimalString(bo.getMinX(), "minX");
        String minY = requireDecimalString(bo.getMinY(), "minY");
        String maxX = requireDecimalString(bo.getMaxX(), "maxX");
        String maxY = requireDecimalString(bo.getMaxY(), "maxY");

        if (!crsTransformMapper.existsSrid(sourceEpsg)) {
            throw new BusinessException(400, "PostGIS 未注册源坐标系 EPSG:" + sourceEpsg);
        }
        if (!crsTransformMapper.existsSrid(targetEpsg)) {
            throw new BusinessException(400, "PostGIS 未注册目标坐标系 EPSG:" + targetEpsg);
        }

        try {
            Map<String, Object> row;
            if (sourceEpsg == targetEpsg) {
                row = crsTransformMapper.normalizeEnvelope(minX, minY, maxX, maxY);
            } else {
                row = crsTransformMapper.transformEnvelope(sourceEpsg, targetEpsg, minX, minY, maxX, maxY);
            }
            if (row == null || row.isEmpty()) {
                throw new BusinessException(500, "坐标系转换无结果");
            }
            String west = asCoordText(row.get("west"));
            String south = asCoordText(row.get("south"));
            String east = asCoordText(row.get("east"));
            String north = asCoordText(row.get("north"));
            if (targetEpsg == 4326) {
                assertLonLatText(west, south, east, north);
            }
            return CrsTransformBboxVO.builder()
                    .sourceEpsg(sourceEpsg)
                    .targetEpsg(targetEpsg)
                    .west(west)
                    .south(south)
                    .east(east)
                    .north(north)
                    .build();
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            log.warn("operation=CRS_TRANSFORM outcome=FAILED source={} target={} errorClass={}",
                    sourceEpsg, targetEpsg, e.getClass().getSimpleName());
            throw new BusinessException(500, "坐标系转换失败");
        }
    }

    private static int requireValidEpsg(Integer epsg, String field) {
        if (epsg == null || epsg <= 0 || epsg >= 32767) {
            throw new BusinessException(400, field + " 非法");
        }
        return epsg;
    }

    private static String requireDecimalString(String raw, String field) {
        if (!StringUtils.hasText(raw)) {
            throw new BusinessException(400, field + " 不能为空");
        }
        String value = raw.trim();
        if (!DECIMAL_PATTERN.matcher(value).matches()) {
            throw new BusinessException(400, field + " 不是合法十进制数值");
        }
        return value;
    }

    private static String asCoordText(Object value) {
        if (value == null) {
            throw new BusinessException(500, "转换结果字段为空");
        }
        String text = String.valueOf(value).trim();
        if (!StringUtils.hasText(text) || "null".equalsIgnoreCase(text)) {
            throw new BusinessException(500, "转换结果字段为空");
        }
        return text;
    }

    private static void assertLonLatText(String west, String south, String east, String north) {
        // 仅做粗校验；比较用 double 不影响入参精度链路
        double w = Double.parseDouble(west);
        double s = Double.parseDouble(south);
        double e = Double.parseDouble(east);
        double n = Double.parseDouble(north);
        if (w < -180 || e > 180 || s < -90 || n > 90) {
            throw new BusinessException(500, "转换结果经纬度超出合法范围，请检查源坐标系是否正确");
        }
        if (e - w < 1e-12 || n - s < 1e-12) {
            throw new BusinessException(500, "转换结果包围盒无效");
        }
    }

    private static String truncate(String msg, int max) {
        if (msg == null) {
            return "";
        }
        return msg.length() <= max ? msg : msg.substring(0, max);
    }
}
