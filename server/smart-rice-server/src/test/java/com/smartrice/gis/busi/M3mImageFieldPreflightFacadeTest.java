package com.smartrice.gis.busi;

import com.smartrice.gis.algorithm.facade.AlgorithmStrategy;
import com.smartrice.gis.algorithm.facade.BusiAlgorithmFacadeImpl;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.ToolEligibilityService;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class M3mImageFieldPreflightFacadeTest {

    @Test
    void invalidRasterScopeStopsBeforeUavStrategyCanCallCanonical() {
        long taskId = 77L;
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(taskId);
        task.setAlgorithmMode("uav_multispectral");

        BusiPrescriptionTaskMapper taskMapper = mock(BusiPrescriptionTaskMapper.class);
        when(taskMapper.selectById(taskId)).thenReturn(task);
        ToolEligibilityService eligibility = mock(ToolEligibilityService.class);
        doThrow(new BusinessException(422, "影像尚未通过上海市服务范围校验或显式裁剪"))
                .when(eligibility).requireTaskEligible(task);
        AlgorithmStrategy uavStrategy = mock(AlgorithmStrategy.class);

        BusiAlgorithmFacadeImpl facade = new BusiAlgorithmFacadeImpl();
        ReflectionTestUtils.setField(facade, "taskMapper", taskMapper);
        ReflectionTestUtils.setField(facade, "toolEligibilityService", eligibility);
        ReflectionTestUtils.setField(facade, "strategies", List.of(uavStrategy));

        assertThrows(BusinessException.class, () -> facade.generate(taskId));

        verify(eligibility).requireTaskEligible(task);
        verifyNoInteractions(uavStrategy);
    }
}
