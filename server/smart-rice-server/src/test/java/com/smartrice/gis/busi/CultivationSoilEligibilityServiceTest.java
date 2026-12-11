package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.CultivationSoilMapper;
import com.smartrice.gis.mapper.PlantingPlanFieldMapper;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.domain.TbPlantingPlanField;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.models.vo.CultivationSoilEligibilityVO;
import com.smartrice.gis.models.vo.SoilSampleValueVO;
import com.smartrice.gis.models.vo.SoilDatasetBindingVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.service.SoilDatasetBindingService;
import com.smartrice.gis.service.impl.CultivationSoilEligibilityServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CultivationSoilEligibilityServiceTest {
    private CultivationSoilEligibilityServiceImpl service;
    private CultivationSoilMapper mapper;
    private PlantingPlanFieldMapper planFieldMapper;
    private SpatialServiceAreaService serviceArea;
    private FarmScopeService authorization;
    private SamplingDatasetService samplingDatasetService;
    private SoilDatasetBindingService soilDatasetBindingService;

    @BeforeEach
    void setUp() throws Exception {
        service = new CultivationSoilEligibilityServiceImpl();
        mapper = mock(CultivationSoilMapper.class);
        planFieldMapper = mock(PlantingPlanFieldMapper.class);
        serviceArea = mock(SpatialServiceAreaService.class);
        authorization = mock(FarmScopeService.class);
        samplingDatasetService = mock(SamplingDatasetService.class);
        soilDatasetBindingService = mock(SoilDatasetBindingService.class);
        inject("mapper", mapper);
        inject("planFieldMapper", planFieldMapper);
        inject("serviceArea", serviceArea);
        inject("authorization", authorization);
        inject("samplingDatasetService", samplingDatasetService);
        inject("soilDatasetBindingService", soilDatasetBindingService);
        inject("primarySamples", mock(com.smartrice.gis.service.PrimarySoilSampleService.class));
        inject("objectMapper", new ObjectMapper());
        inject("minSamples", 3);
        inject("maxNeighbors", 8);
        inject("maxDistanceM", 750d);
        inject("power", 2d);
        when(mapper.datasetHash(anyLong(), anyLong())).thenReturn("dataset-hash");
        when(samplingDatasetService.listAvailable(anyLong())).thenReturn(List.of(dataset()));
        when(samplingDatasetService.requireActiveForField(anyLong(), anyLong())).thenReturn(dataset());
        SoilDatasetBindingVO binding = new SoilDatasetBindingVO();
        binding.setFieldId(1L); binding.setDatasetId(10L); binding.setValidForCultivation(true);
        when(soilDatasetBindingService.requireCurrent(anyLong())).thenReturn(binding);
        when(mapper.insertProvenance(anyLong(),anyLong(),anyString(),any(),anyString(),anyString(),
                nullable(Long.class),nullable(String.class),nullable(String.class),anyString(),anyInt(),
                nullable(java.math.BigDecimal.class),nullable(java.math.BigDecimal.class),anyString())).thenReturn(1);
    }

    @Test void noFieldDenied() {
        BusinessException ex=assertThrows(BusinessException.class,()->service.evaluate(null,false));
        assertEquals(422,ex.getCode());
    }

    @Test void missingExplicitBindingFailsBeforeSoilQuery() {
        when(soilDatasetBindingService.requireCurrent(1L))
                .thenThrow(new BusinessException(422, "binding required"));
        assertThrows(BusinessException.class, () -> service.evaluate(1L, false));
        verify(mapper, never()).selectSamples(anyLong(), anyLong(), anyString());
    }

    @Test void fieldOutsideShanghaiDenied() {
        doThrow(new BusinessException(422,"outside")).when(serviceArea).requireFieldWithin(1L);
        assertThrows(BusinessException.class,()->service.evaluate(1L,false));
    }

    @Test void completeMeasuredSoilPasses() {
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(List.of(measured(1,10)));
        CultivationSoilEligibilityVO out=service.evaluate(1L,false);
        assertEquals("READY_MEASURED",out.getStatus());
        assertEquals(CultivationSoilEligibilityServiceImpl.REQUIRED_VARIABLES,out.getMeasuredVariables());
    }

    @Test void oneMissingVariableWithQualifiedInterpolationPasses() {
        when(mapper.selectSamples(eq(1L),anyLong(),eq("organic_matter_g_per_kg"))).thenReturn(List.of(measured(1,20)));
        when(mapper.selectSamples(eq(1L),anyLong(),eq("total_n_g_per_kg"))).thenReturn(interpolationPoints());
        CultivationSoilEligibilityVO out=service.evaluate(1L,false);
        assertEquals("READY_WITH_INTERPOLATION",out.getStatus());
        assertEquals(List.of("organic_matter_g_per_kg"),out.getMeasuredVariables());
        assertEquals(List.of("total_n_g_per_kg"),out.getInterpolatedVariables());
    }

    @Test void multipleMissingVariablesEachQualifiedPass() {
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(interpolationPoints());
        assertEquals("READY_WITH_INTERPOLATION",service.evaluate(1L,false).getStatus());
    }

    @Test void insufficientSamplesDenied() {
        when(mapper.selectSamples(eq(1L),anyLong(),eq("organic_matter_g_per_kg"))).thenReturn(List.of(measured(1,20)));
        when(mapper.selectSamples(eq(1L),anyLong(),eq("total_n_g_per_kg")))
                .thenReturn(List.of(sample(2,100,10,false),sample(3,200,11,false)));
        CultivationSoilEligibilityVO out=service.evaluate(1L,false);
        assertEquals("BLOCKED_INTERPOLATION_QUALITY",out.getStatus());
    }

    @Test void samplesTooFarAreAbsentAndDenied() {
        when(mapper.selectSamples(eq(1L),anyLong(),eq("organic_matter_g_per_kg"))).thenReturn(List.of(measured(1,20)));
        when(mapper.selectSamples(eq(1L),anyLong(),eq("total_n_g_per_kg"))).thenReturn(List.of());
        assertEquals("BLOCKED_MISSING_DATA",service.evaluate(1L,false).getStatus());
    }

    @Test void missingInterpolationProvenanceDeniesReadyResult() {
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(interpolationPoints());
        when(mapper.insertProvenance(anyLong(),anyLong(),anyString(),any(),anyString(),anyString(),
                nullable(Long.class),nullable(String.class),nullable(String.class),anyString(),anyInt(),
                nullable(java.math.BigDecimal.class),nullable(java.math.BigDecimal.class),anyString())).thenReturn(0);
        BusinessException ex=assertThrows(BusinessException.class,()->service.evaluate(1L,true));
        assertEquals(500,ex.getCode());
    }

    @Test void measuredValueIsNeverOverwrittenByInterpolation() {
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(List.of(
                measured(1,7),sample(2,100,99,false),sample(3,200,99,false),sample(4,300,99,false)));
        CultivationSoilEligibilityVO out=service.evaluate(1L,false);
        assertEquals("READY_MEASURED",out.getStatus());
        assertTrue(out.getVariables().values().stream().allMatch(v->"MEASURED".equals(v.getStatus()) && v.getValue()==7));
    }

    @Test void farmAssociatedFieldWithoutFarmAuthorizationDenied() {
        TbPlantingPlan plan=plan(77L);
        when(planFieldMapper.selectList(any())).thenReturn(List.of(planField()));
        doThrow(new BusinessException(403,"farm denied")).when(authorization).requireFieldAccess(77L,1L);
        assertThrows(BusinessException.class,()->service.requireReady(plan));
    }

    @Test void validShanghaiFieldWithoutFarmAssociationIsNotAutomaticallyDenied() {
        TbPlantingPlan plan=plan(null);
        when(planFieldMapper.selectList(any())).thenReturn(List.of(planField()));
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(List.of(measured(1,10)));
        assertEquals("READY_MEASURED",service.requireReady(plan).getStatus());
    }

    @Test void multiFieldPlanPassesOnlyAfterEveryFieldIsReady() {
        TbPlantingPlan plan=plan(77L);
        when(planFieldMapper.selectList(any())).thenReturn(List.of(planField(1L),planField(2L)));
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(List.of(measured(1,10)));
        when(mapper.selectSamples(eq(2L),anyLong(),anyString())).thenReturn(List.of(measured(2,12)));

        assertEquals("READY_MEASURED",service.requireReady(plan).getStatus());
        verify(authorization).requireFieldAccess(77L,1L);
        verify(authorization).requireFieldAccess(77L,2L);
    }

    @Test void multiFieldPlanFailsAsOneBatchWhenAnyFieldIsBlocked() {
        TbPlantingPlan plan=plan(77L);
        when(planFieldMapper.selectList(any())).thenReturn(List.of(planField(1L),planField(2L)));
        when(mapper.selectSamples(eq(1L),anyLong(),anyString())).thenReturn(List.of(measured(1,10)));
        when(mapper.selectSamples(eq(2L),anyLong(),anyString())).thenReturn(List.of());

        BusinessException error=assertThrows(BusinessException.class,()->service.requireReady(plan));
        assertTrue(error.getMessage().contains("整批不提交"));
        assertTrue(error.getMessage().contains("2["));
    }

    private TbPlantingPlan plan(Long farmId) {
        TbPlantingPlan p=new TbPlantingPlan();p.setId(9L);p.setFarmId(farmId);return p;
    }
    private TbPlantingPlanField planField() {
        return planField(1L);
    }
    private TbPlantingPlanField planField(long fieldId) {
        TbPlantingPlanField f=new TbPlantingPlanField();f.setFieldId(fieldId);f.setSamplingDatasetId(10L);f.setSort((int)fieldId);return f;
    }
    private SamplingDataset dataset() {
        SamplingDataset dataset = new SamplingDataset(); dataset.setId(10L); dataset.setFieldId(1L);
        dataset.setStatus("ACTIVE"); dataset.setValidationStatus("VALID"); dataset.setPointCount(3); return dataset;
    }
    private List<SoilSampleValueVO> interpolationPoints() {
        return List.of(sample(2,100,10,false),sample(3,200,12,false),sample(4,300,14,false));
    }
    private SoilSampleValueVO measured(long id,double value) { return sample(id,0,value,true); }
    private SoilSampleValueVO sample(long id,double distance,double value,boolean inside) {
        SoilSampleValueVO s=new SoilSampleValueVO();s.setSampleId(id);s.setLongitude(121d+id/10000d);
        s.setLatitude(31d+id/10000d);s.setDistanceM(distance);s.setValue(value);s.setInsideField(inside);s.setUnit("g/kg");return s;
    }
    private void inject(String name,Object value) throws Exception {
        Field f=CultivationSoilEligibilityServiceImpl.class.getDeclaredField(name);f.setAccessible(true);f.set(service,value);
    }
}
