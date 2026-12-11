package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.PrescriptionTaskMapper;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.impl.PrescriptionTaskServiceImpl;
import org.apache.ibatis.annotations.Select;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.lang.reflect.Method;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PrescriptionTaskFarmScopeTest {

    private static final long FARM_ID = 2100812920000000001L;
    private static final long FIELD_ID = 2101161739145691138L;
    private static final String AREA_CODE = "SHANGHAI_CHONGMING";

    private PrescriptionTaskMapper mapper;
    private FarmScopeService farmScopeService;
    private SpatialServiceAreaService spatialServiceAreaService;
    private PrescriptionTaskServiceImpl service;

    @BeforeEach
    void setUp() {
        mapper = mock(PrescriptionTaskMapper.class);
        farmScopeService = mock(FarmScopeService.class);
        spatialServiceAreaService = mock(SpatialServiceAreaService.class);
        service = new PrescriptionTaskServiceImpl();

        SpatialServiceAreaVO area = new SpatialServiceAreaVO();
        area.setAreaCode(AREA_CODE);
        when(spatialServiceAreaService.requireAuthoritativeArea()).thenReturn(area);
        when(farmScopeService.requireActiveFarm(null)).thenReturn(FARM_ID);

        ReflectionTestUtils.setField(service, "baseMapper", mapper);
        ReflectionTestUtils.setField(service, "farmScopeService", farmScopeService);
        ReflectionTestUtils.setField(service, "spatialServiceAreaService", spatialServiceAreaService);
    }

    @Test
    void buildAoiUsesAuthorizedActiveFarmForCentroidsAndUnion() {
        SoilFieldCentroidDTO field = mock(SoilFieldCentroidDTO.class);
        when(field.getId()).thenReturn(FIELD_ID);
        when(field.getArea()).thenReturn(BigDecimal.ONE);
        when(mapper.selectFieldCentroidsByIds(FARM_ID, AREA_CODE, List.of(FIELD_ID)))
                .thenReturn(List.of(field));
        when(mapper.selectUnionAoiGeojsonByFieldIds(FARM_ID, AREA_CODE, List.of(FIELD_ID)))
                .thenReturn("{\"type\":\"Polygon\",\"coordinates\":[]}");

        Map<String, Object> result = service.buildAoiFromFields(List.of(FIELD_ID));

        assertEquals(List.of(FIELD_ID), result.get("fieldIds"));
        verify(farmScopeService).requireActiveFarm(null);
        verify(farmScopeService).requireFieldAccess(FARM_ID, FIELD_ID);
        verify(spatialServiceAreaService).requireFieldWithin(FIELD_ID);
        verify(mapper).selectFieldCentroidsByIds(FARM_ID, AREA_CODE, List.of(FIELD_ID));
        verify(mapper).selectUnionAoiGeojsonByFieldIds(FARM_ID, AREA_CODE, List.of(FIELD_ID));
    }

    @Test
    void missingFarmContextFailsClosedBeforeAnyFieldQuery() {
        when(farmScopeService.requireActiveFarm(null))
                .thenThrow(new BusinessException(422, "FARM_CONTEXT_REQUIRED"));

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> service.buildAoiFromFields(List.of(FIELD_ID)));

        assertEquals(422, error.getCode());
        verify(mapper, never()).selectFieldCentroidsByIds(null, AREA_CODE, List.of(FIELD_ID));
    }

    @Test
    void foreignFarmFieldIsRejectedBeforeMapperQuery() {
        doThrow(new BusinessException(404, "field not found"))
                .when(farmScopeService).requireFieldAccess(FARM_ID, FIELD_ID);

        assertThrows(BusinessException.class, () -> service.buildAoiFromFields(List.of(FIELD_ID)));

        verify(mapper, never()).selectFieldCentroidsByIds(FARM_ID, AREA_CODE, List.of(FIELD_ID));
        verify(mapper, never()).selectUnionAoiGeojsonByFieldIds(FARM_ID, AREA_CODE, List.of(FIELD_ID));
    }

    @Test
    void emptyFieldListFailsWithoutCentroidOrUnionQuery() {
        BusinessException error = assertThrows(
                BusinessException.class,
                () -> service.buildAoiFromFields(List.of()));

        assertEquals(400, error.getCode());
        verify(mapper, never()).selectFieldCentroidsByIds(FARM_ID, AREA_CODE, List.of());
        verify(mapper, never()).selectUnionAoiGeojsonByFieldIds(FARM_ID, AREA_CODE, List.of());
    }

    @Test
    void centroidAndUnionSqlRequireFarmAndKeepSpatialEligibilityGates() throws Exception {
        assertScopedPostgresSql(
                PrescriptionTaskMapper.class.getMethod(
                        "selectFieldsByBbox", Long.class, String.class,
                        double.class, double.class, double.class, double.class));
        assertScopedPostgresSql(
                PrescriptionTaskMapper.class.getMethod(
                        "selectFieldCentroidsByIds", Long.class, String.class, java.util.Collection.class));
        assertScopedPostgresSql(
                PrescriptionTaskMapper.class.getMethod(
                        "selectUnionAoiGeojsonByFieldIds", Long.class, String.class, java.util.Collection.class));
    }

    private static void assertScopedPostgresSql(Method method) {
        String sql = String.join("\n", method.getAnnotation(Select.class).value());
        assertTrue(sql.contains("farm_id = #{farmId}"));
        assertFalse(sql.contains("#{farmId} IS NULL"));
        assertTrue(sql.contains("test_only = false"));
        assertTrue(sql.contains("scope_status = 'VALID'"));
        assertTrue(sql.contains("ST_IsValid(geom)"));
        assertTrue(sql.contains("ST_SRID(geom) = 4326"));
        assertTrue(sql.contains("spatial_service_area"));
        assertTrue(sql.contains("ST_CoveredBy"));
    }
}
