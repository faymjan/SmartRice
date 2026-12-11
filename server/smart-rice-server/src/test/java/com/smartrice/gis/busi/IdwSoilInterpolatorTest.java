package com.smartrice.gis.busi;

import com.smartrice.gis.models.vo.SoilSampleValueVO;
import com.smartrice.gis.models.vo.SoilVariableEligibilityVO;
import com.smartrice.gis.service.IdwSoilInterpolator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class IdwSoilInterpolatorTest {
    @Test void outputIsDeterministic() {
        List<SoilSampleValueVO> points=new ArrayList<>(List.of(s(1,0,0,100,10,false,"g/kg"),s(2,1,0,200,20,false,"g/kg"),s(3,0,1,300,30,false,"g/kg")));
        double a=run(points,3).getValue(); Collections.reverse(points); double b=run(points,3).getValue();
        assertEquals(a,b,1e-12);
    }

    @Test void exactLocationDoesNotDivideByZero() {
        SoilVariableEligibilityVO v=run(List.of(s(1,0,0,0,9,false,"g/kg"),s(2,1,0,10,20,false,"g/kg"),s(3,0,1,20,30,false,"g/kg")),3);
        assertEquals(9,v.getValue()); assertTrue(Double.isFinite(v.getValue()));
    }

    @Test void measuredValueAlwaysPrecedesInterpolation() {
        SoilVariableEligibilityVO v=run(List.of(s(1,0,0,50,8,true,"g/kg"),s(2,1,0,10,100,false,"g/kg"),s(3,0,1,20,100,false,"g/kg")),3);
        assertEquals("MEASURED",v.getStatus()); assertEquals(8,v.getValue()); assertEquals(1L,v.getSourceTestId());
    }

    @Test void unitConsistencyIsRequired() {
        SoilVariableEligibilityVO v=run(List.of(s(1,0,0,10,8,false,"g/kg"),s(2,1,0,20,9,false,"mg/kg"),s(3,0,1,30,10,false,"g/kg")),3);
        assertEquals("BLOCKED",v.getStatus()); assertEquals("UNIT_MISMATCH",v.getFailureReason());
    }

    @Test void sampleCountAndDistanceGatesFailClosed() {
        assertEquals("INSUFFICIENT_SAMPLES",run(List.of(s(1,0,0,10,8,false,"g/kg"),s(2,1,0,20,9,false,"g/kg")),3).getFailureReason());
        SoilVariableEligibilityVO far=IdwSoilInterpolator.evaluate("total_n_g_per_kg",List.of(s(1,0,0,800,8,false,"g/kg"),s(2,1,0,900,9,false,"g/kg"),s(3,0,1,1000,10,false,"g/kg")),3,8,750,2,"hash");
        assertEquals("MISSING",far.getFailureReason());
    }

    @Test void duplicateCoordinatesAreNotIndependentSamples() {
        SoilVariableEligibilityVO v=run(List.of(s(1,0,0,10,8,false,"g/kg"),s(2,0,0,11,9,false,"g/kg"),s(3,1,0,20,10,false,"g/kg")),3);
        assertEquals("INSUFFICIENT_SAMPLES",v.getFailureReason());
    }

    @Test void catastrophicOutlierIsExcluded() {
        SoilVariableEligibilityVO v=run(List.of(s(1,0,0,10,10,false,"g/kg"),s(2,1,0,20,11,false,"g/kg"),s(3,0,1,30,12,false,"g/kg"),s(4,1,1,40,10000,false,"g/kg")),3);
        assertEquals("INTERPOLATED",v.getStatus()); assertTrue(v.getValue()<20);
    }

    private SoilVariableEligibilityVO run(List<SoilSampleValueVO> p,int min) {
        return IdwSoilInterpolator.evaluate("total_n_g_per_kg",p,min,8,750,2,"hash");
    }
    private SoilSampleValueVO s(long id,double x,double y,double distance,double value,boolean measured,String unit) {
        SoilSampleValueVO s=new SoilSampleValueVO();s.setSampleId(id);s.setLongitude(x);s.setLatitude(y);s.setDistanceM(distance);s.setValue(value);s.setInsideField(measured);s.setUnit(unit);return s;
    }
}
