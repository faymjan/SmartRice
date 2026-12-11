package com.smartrice.gis.service;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.FarmMapper;
import com.smartrice.gis.models.vo.FarmVO;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DeploymentFarmContextTest {
    @Test
    void missingConfigurationOnlyBlocksFarmSpecificAccess() throws Exception {
        DeploymentFarmContext context = context("", mock(FarmMapper.class));
        assertEquals(null, context.configuredFarmOrNull());
        BusinessException error = assertThrows(BusinessException.class, context::requireFarm);
        assertEquals(422, error.getCode());
        assertEquals(true, error.getMessage().contains("FARM_CONTEXT_REQUIRED"));
    }

    @Test
    void defaultBusinessFarmDoesNotRequireAnAuthoritativeBoundary() throws Exception {
        FarmMapper mapper = mock(FarmMapper.class);
        FarmVO farm = farm(101L);
        when(mapper.selectActiveFarmByCode("GUANGMING", false)).thenReturn(farm);
        when(mapper.isBoundaryEligible(101L)).thenReturn(false);
        DeploymentFarmContext context = context("GUANGMING", mapper);
        context.validateConfiguredFarm();
        assertEquals(101L, context.requireFarmId());
    }

    @Test
    void configuredButMissingFarmFailsConfigurationAndFarmSpecificAccess() throws Exception {
        DeploymentFarmContext context = context("MISSING", mock(FarmMapper.class));
        assertThrows(IllegalStateException.class, context::validateConfiguredFarm);
        BusinessException error = assertThrows(BusinessException.class, context::requireFarm);
        assertEquals(422, error.getCode());
        assertEquals(true, error.getMessage().contains("FARM_CONTEXT_REQUIRED"));
    }

    @Test
    void configuredEligibleFarmIsTheOnlyResolvedDeploymentScope() throws Exception {
        FarmMapper mapper = mock(FarmMapper.class);
        FarmVO farm = farm(101L);
        when(mapper.selectActiveFarmByCode("GUANGMING", false)).thenReturn(farm);
        when(mapper.isBoundaryEligible(101L)).thenReturn(true);
        DeploymentFarmContext context = context(" GUANGMING ", mapper);
        context.validateConfiguredFarm();
        assertEquals(101L, context.requireFarmId());
    }

    private static DeploymentFarmContext context(String farmCode, FarmMapper mapper) throws Exception {
        DeploymentFarmContext context = new DeploymentFarmContext();
        inject(context, "configuredFarmCode", farmCode);
        inject(context, "allowTestFarm", false);
        inject(context, "farmMapper", mapper);
        return context;
    }

    private static FarmVO farm(Long id) {
        FarmVO farm = new FarmVO();
        farm.setId(id);
        farm.setFarmCode("GUANGMING");
        farm.setBoundaryVersion(1L);
        return farm;
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }
}
