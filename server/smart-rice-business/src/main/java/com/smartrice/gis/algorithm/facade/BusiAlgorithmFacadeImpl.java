package com.smartrice.gis.algorithm.facade;

import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressSseHub;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;
import com.smartrice.gis.service.busi.BusiPrescriptionTaskService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.ToolEligibilityService;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

@Service
public class BusiAlgorithmFacadeImpl implements BusiAlgorithmFacade {

    @Resource
    private BusiPrescriptionTaskMapper taskMapper;

    @Resource
    private BusiPrescriptionTaskService busiPrescriptionTaskService;

    @Resource
    private AlgorithmRedisMessageRouter messageRouter;

    @Resource
    private List<AlgorithmStrategy> strategies;

    @Resource
    private AlgorithmProgressSseHub algorithmProgressSseHub;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private ToolEligibilityService toolEligibilityService;

    private Map<String, AlgorithmStrategy> byType;

    @PostConstruct
    public void init() {
        byType = strategies.stream().collect(Collectors.toMap(AlgorithmStrategy::supportedType, Function.identity()));
        strategies.forEach(messageRouter::registerHandler);
    }

    @Override
    public BusiPrescriptionTaskVO generate(Long taskId) {
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        // Authorization and tool eligibility are deliberately separate gates.
        // No command is emitted before owner/Farm authorization and the
        // tool-specific Shanghai service-area requirements both pass.
        toolEligibilityService.requireTaskEligible(task);
        if (BusiTaskStatusEnum.RUNNING.getCode().equals(task.getStatus())) {
            throw new BusinessException(409, "任务已在运行中");
        }
        BusiAlgorithmModeEnum mode = BusiAlgorithmModeEnum.require(task.getAlgorithmMode());
        if (mode != BusiAlgorithmModeEnum.RGB
                && mode != BusiAlgorithmModeEnum.SATELLITE
                && mode != BusiAlgorithmModeEnum.UAV_MULTISPECTRAL) {
            throw new BusinessException(400, "不支持的算法模式: " + mode.getCode());
        }
        String type = AlgorithmModeTypeMapper.toMessageType(mode);
        AlgorithmStrategy strategy = byType.get(type);
        if (strategy == null) {
            throw new BusinessException(500, "未注册算法策略: " + type);
        }
        strategy.start(task);
        return busiPrescriptionTaskService.getById(taskId);
    }

    @Override
    public void cancel(Long taskId) {
        BusiPrescriptionTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        farmScopeService.requireTaskAccess(taskId, task.getFarmId());
        String type = AlgorithmModeTypeMapper.toMessageType(task.getAlgorithmMode());
        AlgorithmStrategy strategy = byType.get(type);
        if (strategy != null) {
            strategy.cancel(task);
        }
    }
}
