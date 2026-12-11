package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.SpatialServiceAreaMapper;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.service.impl.SpatialServiceAreaServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class SpatialServiceAreaServiceTest {
    private SpatialServiceAreaMapper mapper;
    private SpatialServiceAreaServiceImpl service;

    @BeforeEach
    void setUp() throws Exception {
        mapper=mock(SpatialServiceAreaMapper.class);
        service=new SpatialServiceAreaServiceImpl();
        inject(service,"mapper",mapper); inject(service,"configuredCode","SHANGHAI");
        SpatialServiceAreaVO area=new SpatialServiceAreaVO();
        area.setAreaCode("SHANGHAI"); area.setAreaName("上海市"); area.setBoundaryStatus("VALID");
        when(mapper.selectActiveByCode("SHANGHAI")).thenReturn(area);
        when(mapper.isBoundaryEligible("SHANGHAI")).thenReturn(true);
    }

    @Test void rgbFullyWithinShanghaiPasses() {
        when(mapper.classifyGeoJson("SHANGHAI","rgb-within")).thenReturn("WITHIN");
        assertTrue(service.classify("rgb-within",false).getEligible());
    }

    @Test void rgbPartialDirectDeniedAndExplicitClipPasses() {
        when(mapper.classifyGeoJson("SHANGHAI","rgb-partial")).thenReturn("PARTIAL_OVERLAP");
        when(mapper.clipGeoJson("SHANGHAI","rgb-partial")).thenReturn("rgb-clipped");
        SpatialScopeResultVO direct=service.classify("rgb-partial",false);
        assertFalse(direct.getEligible()); assertTrue(direct.getExplicitClipRequired());
        SpatialScopeResultVO clipped=service.classify("rgb-partial",true);
        assertTrue(clipped.getEligible()); assertEquals("rgb-clipped",clipped.getScopedGeojson());
    }

    @Test void rgbOutsideShanghaiDenied() {
        when(mapper.classifyGeoJson("SHANGHAI","rgb-outside")).thenReturn("OUTSIDE");
        assertFalse(service.classify("rgb-outside",false).getEligible());
    }

    @Test void multispectralWithinShanghaiPasses() {
        when(mapper.classifyGeoJson("SHANGHAI","m3m-within")).thenReturn("WITHIN");
        assertTrue(service.classify("m3m-within",false).getEligible());
    }

    @Test void satelliteWithinPartialClipAndOutsideFollowSameContract() {
        when(mapper.classifyGeoJson("SHANGHAI","sat-within")).thenReturn("WITHIN");
        when(mapper.classifyGeoJson("SHANGHAI","sat-partial")).thenReturn("PARTIAL_OVERLAP");
        when(mapper.classifyGeoJson("SHANGHAI","sat-outside")).thenReturn("OUTSIDE");
        when(mapper.clipGeoJson("SHANGHAI","sat-partial")).thenReturn("sat-clipped");
        assertTrue(service.classify("sat-within",false).getEligible());
        assertFalse(service.classify("sat-partial",false).getEligible());
        assertTrue(service.classify("sat-partial",true).getEligible());
        assertFalse(service.classify("sat-outside",false).getEligible());
    }

    @Test void unknownCrsAndMissingAuthoritativeBoundaryFailClosed() {
        when(mapper.classifyGeoJson("SHANGHAI","unknown-crs")).thenReturn("UNKNOWN");
        assertFalse(service.classify("unknown-crs",false).getEligible());
        when(mapper.isBoundaryEligible("SHANGHAI")).thenReturn(false);
        assertEquals(503,assertThrows(BusinessException.class,service::requireAuthoritativeArea).getCode());
    }

    private static void inject(Object target,String name,Object value) throws Exception {
        Field f=target.getClass().getDeclaredField(name);f.setAccessible(true);f.set(target,value);
    }
}
