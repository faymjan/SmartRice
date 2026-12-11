package com.smartrice.gis.service;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.FarmMapper;
import com.smartrice.gis.models.vo.FarmVO;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

/**
 * Resolves the optional default Farm assigned to this deployment. The Farm is
 * a business-management context only; tool eligibility is evaluated against
 * the Shanghai service area and must not depend on this component.
 */
@Slf4j
@Component
public class DeploymentFarmContext {
    @Value("${smart-rice.deployment.farm-code:${SMART_DEPLOYMENT_FARM_CODE:}}")
    private String configuredFarmCode;

    @Value("${smart-rice.deployment.allow-test-farm:${SMART_DEPLOYMENT_ALLOW_TEST_FARM:false}}")
    private boolean allowTestFarm;

    @Resource
    private FarmMapper farmMapper;

    @PostConstruct
    void validateConfiguredFarm() {
        if (!StringUtils.hasText(configuredFarmCode)) {
            log.warn("Default Farm is not configured; only Farm-specific business APIs require explicit Farm context");
            return;
        }
        FarmVO farm = resolve();
        if (farm == null) {
            throw new IllegalStateException("Configured default Farm is missing or inactive");
        }
        if (allowTestFarm) {
            log.warn("Deployment Farm TEST_ONLY resolution is enabled explicitly; never enable this in production");
        }
        log.info("Default Farm resolved: code={}, id={}, boundaryVersion={}",
                configuredFarmCode.trim(), farm.getId(), farm.getBoundaryVersion());
    }

    public FarmVO configuredFarmOrNull() {
        if (!StringUtils.hasText(configuredFarmCode)) return null;
        FarmVO farm = resolve();
        if (farm == null) {
            throw new BusinessException(422, "FARM_CONTEXT_REQUIRED: 已配置的业务农场不存在或已停用");
        }
        return farm;
    }

    public FarmVO requireFarm() {
        FarmVO farm = configuredFarmOrNull();
        if (farm == null) throw new BusinessException(422, "FARM_CONTEXT_REQUIRED: 当前功能需要明确的农场业务对象");
        return farm;
    }

    public Long requireFarmId() {
        return requireFarm().getId();
    }

    private FarmVO resolve() {
        return farmMapper.selectActiveFarmByCode(
                configuredFarmCode == null ? null : configuredFarmCode.trim(), allowTestFarm);
    }
}
