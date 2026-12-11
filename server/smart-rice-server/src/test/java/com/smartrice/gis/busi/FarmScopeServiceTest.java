package com.smartrice.gis.busi;

import cn.dev33.satoken.stp.StpUtil;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.FarmMapper;
import com.smartrice.gis.mapper.FarmScopeAuditMapper;
import com.smartrice.gis.mapper.UserFarmMapper;
import com.smartrice.gis.models.bo.farm.FarmAoiScopeBO;
import com.smartrice.gis.models.vo.FarmVO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.DeploymentFarmContext;
import com.smartrice.gis.service.impl.FarmScopeServiceImpl;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.when;
import com.smartrice.gis.constants.UserRoleConstants;

class FarmScopeServiceTest {
    private FarmMapper farmMapper;
    private DeploymentFarmContext deploymentFarmContext;
    private FarmScopeServiceImpl service;
    private MockedStatic<StpUtil> stp;

    @BeforeEach
    void setUp() throws Exception {
        farmMapper = mock(FarmMapper.class);
        deploymentFarmContext = mock(DeploymentFarmContext.class);
        service = new FarmScopeServiceImpl();
        inject(service, "farmMapper", farmMapper);
        inject(service, "deploymentFarmContext", deploymentFarmContext);
        inject(service, "userFarmMapper", mock(UserFarmMapper.class));
        FarmScopeAuditMapper audit = mock(FarmScopeAuditMapper.class);
        when(audit.insert(anyLong(), any(), any(), any(), any(), any(), any(), any())).thenReturn(1);
        inject(service, "auditMapper", audit);

        stp = mockStatic(StpUtil.class);
        stp.when(StpUtil::checkLogin).thenAnswer(ignored -> null);
        stp.when(StpUtil::getLoginIdAsLong).thenReturn(10L);
        stp.when(StpUtil::isLogin).thenReturn(true);
        stp.when(() -> StpUtil.hasRole(UserRoleConstants.ADMIN)).thenReturn(false);
        requestWithFarm("101");
        when(deploymentFarmContext.configuredFarmOrNull()).thenReturn(validFarm(101L));
        when(farmMapper.selectAuthorizedFarm(10L, 101L)).thenReturn(validFarm(101L));
    }

    @AfterEach
    void tearDown() {
        RequestContextHolder.resetRequestAttributes();
        stp.close();
    }

    @Test
    void activeFarmRejectsHeaderBodyMismatch() {
        BusinessException error = assertThrows(BusinessException.class, () -> service.requireActiveFarm(202L));
        assertEquals(403, error.getCode());
    }

    @Test
    void deploymentFarmIsUsedWhenClientDoesNotSupplyFarmContext() {
        requestWithoutFarm();
        assertEquals(101L, service.requireActiveFarm(null));
    }

    @Test
    void clientCannotSwitchAwayFromDeploymentFarmUsingHeader() {
        requestWithFarm("202");
        BusinessException error = assertThrows(BusinessException.class, () -> service.requireActiveFarm(null));
        assertEquals(403, error.getCode());
    }

    @Test
    void explicitAuthorizedFarmWorksWithoutDeploymentFarm() {
        when(deploymentFarmContext.configuredFarmOrNull()).thenReturn(null);
        requestWithoutFarm();
        assertEquals(101L, service.requireActiveFarm(101L));
    }

    @Test
    void authorizedHeaderFarmWorksWithoutDeploymentFarm() {
        when(deploymentFarmContext.configuredFarmOrNull()).thenReturn(null);
        requestWithFarm("101");
        assertEquals(101L, service.requireActiveFarm(null));
    }

    @Test
    void missingDeploymentAndExplicitFarmReturnsFarmContextRequired() {
        when(deploymentFarmContext.configuredFarmOrNull()).thenReturn(null);
        requestWithoutFarm();
        BusinessException error = assertThrows(BusinessException.class, () -> service.requireActiveFarm(null));
        assertEquals(422, error.getCode());
        assertTrue(error.getMessage().contains("FARM_CONTEXT_REQUIRED"));
    }

    @Test
    void unaffiliatedFieldIsAllowedForGeneralEligibilityButDeniedForFarmRecords() {
        when(farmMapper.selectFieldFarmId(303L)).thenReturn(null);
        when(farmMapper.fieldExists(303L)).thenReturn(true);
        assertEquals(null, service.requireFieldFarm(303L));
        BusinessException error = assertThrows(BusinessException.class, () -> service.requireFarmLinkedField(303L));
        assertEquals(422, error.getCode());
        assertTrue(error.getMessage().contains("FARM_CONTEXT_REQUIRED"));
    }

    @Test
    void unauthorizedFarmAndCrossFarmFieldFailClosed() {
        when(farmMapper.selectAuthorizedFarm(10L, 202L)).thenReturn(null);
        assertEquals(403, assertThrows(BusinessException.class, () -> service.requireAuthorizedFarm(202L)).getCode());
        when(farmMapper.isFieldEligible(101L, 303L)).thenReturn(false);
        assertEquals(404, assertThrows(BusinessException.class, () -> service.requireFieldAccess(101L, 303L)).getCode());
    }

    @Test
    void taskOwnerCanAccessAuthorizedFarmTask() {
        when(farmMapper.selectTaskFarmId(77L)).thenReturn(101L);
        when(farmMapper.selectTaskOwnerUserId(77L)).thenReturn(10L);

        service.requireTaskAccess(77L, 101L);
    }

    @Test
    void sameFarmDifferentOwnerCannotReadTask() {
        when(farmMapper.selectTaskFarmId(77L)).thenReturn(101L);
        when(farmMapper.selectTaskOwnerUserId(77L)).thenReturn(11L);

        BusinessException error = assertThrows(BusinessException.class,
                () -> service.requireTaskAccess(77L, 101L));
        assertEquals(404, error.getCode());
        assertEquals("处方任务不存在", error.getMessage());
    }

    @Test
    void partialAoiNeedsExplicitClipAndThenReturnsScopedGeometry() {
        when(farmMapper.isBoundaryEligible(101L)).thenReturn(true);
        when(farmMapper.classifyGeoJson(101L, "partial")).thenReturn("PARTIAL_OVERLAP");
        when(farmMapper.clipGeoJson(101L, "partial")).thenReturn("clipped");
        FarmAoiScopeBO request = new FarmAoiScopeBO();
        request.setFarmId(101L);
        request.setGeojson("partial");
        request.setClipConfirmed(false);
        SpatialScopeResultVO denied = service.classifyAoi(request);
        assertFalse(denied.getEligible());
        assertTrue(denied.getExplicitClipRequired());

        request.setClipConfirmed(true);
        SpatialScopeResultVO clipped = service.classifyAoi(request);
        assertTrue(clipped.getEligible());
        assertEquals("WITHIN", clipped.getClassification());
        assertEquals("clipped", clipped.getScopedGeojson());
    }

    @Test
    void farmBoundaryOperationFailsClosedWhenPrimaryFarmBoundaryIsUnresolved() {
        when(farmMapper.isBoundaryEligible(101L)).thenReturn(false);
        FarmAoiScopeBO request = new FarmAoiScopeBO();
        request.setFarmId(101L);
        request.setGeojson("farm-boundary-dependent-aoi");

        SpatialScopeResultVO denied = service.classifyAoi(request);

        assertFalse(denied.getEligible());
        assertFalse(denied.getExplicitClipRequired());
        assertEquals("UNKNOWN", denied.getClassification());
        assertEquals("FARM_BOUNDARY_UNRESOLVED", denied.getReason());
    }

    @Test
    void asyncResultMayUsePersistedTaskFieldsWhenFarmBoundaryIsUnresolved() {
        when(farmMapper.isBoundaryEligible(101L)).thenReturn(false);
        when(farmMapper.countTaskFieldsInvalidWithoutFarmBoundary(77L, 101L)).thenReturn(0L);
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(77L);
        task.setFarmId(101L);
        task.setScopeStatus("VALID");

        service.revalidateTaskScopeForResult(task);
    }

    @Test
    void asyncResultStillRejectsInvalidPersistedTaskFieldsWithoutFarmBoundary() {
        when(farmMapper.isBoundaryEligible(101L)).thenReturn(false);
        when(farmMapper.countTaskFieldsInvalidWithoutFarmBoundary(77L, 101L)).thenReturn(1L);
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(77L);
        task.setFarmId(101L);
        task.setScopeStatus("VALID");

        assertEquals(409, assertThrows(BusinessException.class,
                () -> service.revalidateTaskScopeForResult(task)).getCode());
    }

    private void requestWithFarm(String farmId) {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader(FarmScopeServiceImpl.FARM_HEADER, farmId);
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
    }

    private void requestWithoutFarm() {
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(new MockHttpServletRequest()));
    }

    private FarmVO validFarm(Long id) {
        FarmVO farm = new FarmVO();
        farm.setId(id);
        farm.setBoundaryStatus("VALID");
        return farm;
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }
}
