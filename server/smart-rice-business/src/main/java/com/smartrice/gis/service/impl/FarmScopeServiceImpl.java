package com.smartrice.gis.service.impl;

import cn.dev33.satoken.stp.StpUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.constants.UserRoleConstants;
import com.smartrice.gis.mapper.FarmMapper;
import com.smartrice.gis.mapper.FarmScopeAuditMapper;
import com.smartrice.gis.mapper.UserFarmMapper;
import com.smartrice.gis.models.bo.farm.FarmAoiScopeBO;
import com.smartrice.gis.models.domain.BusiFarm;
import com.smartrice.gis.models.domain.SysUserFarm;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.vo.FarmVO;
import com.smartrice.gis.models.vo.SpatialScopeResultVO;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.DeploymentFarmContext;
import jakarta.annotation.Resource;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@Service
public class FarmScopeServiceImpl implements FarmScopeService {
    public static final String FARM_HEADER = "X-Farm-Id";
    private static final String FARM_CONTEXT_REQUIRED = "FARM_CONTEXT_REQUIRED";

    @Resource private FarmMapper farmMapper;
    @Resource private UserFarmMapper userFarmMapper;
    @Resource private FarmScopeAuditMapper auditMapper;
    @Resource private DeploymentFarmContext deploymentFarmContext;

    @Override
    public Long currentUserId() {
        StpUtil.checkLogin();
        return StpUtil.getLoginIdAsLong();
    }

    @Override
    public List<FarmVO> listAuthorizedFarms() {
        return farmMapper.selectAuthorizedFarms(currentUserId());
    }

    @Override
    public List<FarmVO> listAllActiveFarms() {
        return farmMapper.selectAllActiveFarms();
    }

    @Override
    public List<Long> listUserFarmIds(Long userId) {
        if (userId == null || userId <= 0) throw new BusinessException(400, "userId is required");
        return userFarmMapper.selectActiveFarmIds(userId);
    }

    @Override
    public FarmVO requireAuthorizedFarm(Long farmId) {
        if (farmId == null || farmId <= 0) {
            throw new BusinessException(400, "farmId is required");
        }
        FarmVO farm = farmMapper.selectAuthorizedFarm(currentUserId(), farmId);
        if (farm == null) {
            audit(farmId, "FARM_ACCESS", "FARM", String.valueOf(farmId), "DENY", "not authorized");
            throw new BusinessException(403, "当前账号未获授权访问该农场");
        }
        return farm;
    }

    @Override
    public Long requireActiveFarm(Long explicitFarmId) {
        FarmVO configuredFarm = deploymentFarmContext.configuredFarmOrNull();
        Long deploymentFarmId = configuredFarm == null ? null : configuredFarm.getId();
        Long headerFarm = requestFarmId();
        if (headerFarm != null && explicitFarmId != null && !Objects.equals(headerFarm, explicitFarmId)) {
            throw new BusinessException(403, "请求中的农场上下文不一致");
        }
        Long requestedFarmId = explicitFarmId != null ? explicitFarmId : headerFarm;
        if (deploymentFarmId != null && requestedFarmId != null && !Objects.equals(requestedFarmId, deploymentFarmId)) {
            Long attemptedFarm = explicitFarmId != null ? explicitFarmId : headerFarm;
            audit(deploymentFarmId, "DEPLOYMENT_FARM_MISMATCH", "FARM", String.valueOf(attemptedFarm),
                    "DENY", "client attempted to change single-Farm deployment scope");
            throw new BusinessException(403, "请求范围不属于当前部署农场");
        }
        Long activeFarmId = deploymentFarmId != null ? deploymentFarmId : requestedFarmId;
        if (activeFarmId == null) {
            throw new BusinessException(422, FARM_CONTEXT_REQUIRED + ": 当前功能需要农场上下文");
        }
        requireAuthorizedFarm(activeFarmId);
        return activeFarmId;
    }

    @Override
    public void requireFieldAccess(Long farmId, Long fieldId) {
        if (fieldId == null || !Boolean.TRUE.equals(farmMapper.fieldExists(fieldId))) {
            throw new BusinessException(404, "地块不存在");
        }
        Long storedFarm = farmMapper.selectFieldFarmId(fieldId);
        if (storedFarm == null) {
            if (farmId != null) throw new BusinessException(404, "地块不存在");
            return;
        }
        if (farmId != null && !Objects.equals(farmId, storedFarm)) {
            audit(storedFarm, "FIELD_ACCESS", "FIELD", String.valueOf(fieldId), "DENY", "cross-farm field id");
            throw new BusinessException(404, "地块不存在");
        }
        requireAuthorizedFarm(storedFarm);
    }

    @Override
    public Long requireFieldFarm(Long fieldId) {
        Long farmId = farmMapper.selectFieldFarmId(fieldId);
        if (farmId == null && !Boolean.TRUE.equals(farmMapper.fieldExists(fieldId))) {
            throw new BusinessException(404, "地块不存在");
        }
        requireFieldAccess(farmId, fieldId);
        return farmId;
    }

    @Override
    public Long requireFarmLinkedField(Long fieldId) {
        Long farmId = requireFieldFarm(fieldId);
        if (farmId == null) {
            throw new BusinessException(422, FARM_CONTEXT_REQUIRED + ": 当前功能需要已关联农场的田块");
        }
        return farmId;
    }

    @Override
    public Long requireTaskAccess(Long taskId) {
        Long farmId = farmMapper.selectTaskFarmId(taskId);
        Long owner = farmMapper.selectTaskOwnerUserId(taskId);
        if (farmId == null && owner == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        requireTaskAccess(taskId, farmId);
        return farmId;
    }

    @Override
    public void requireTaskAccess(Long taskId, Long farmId) {
        Long storedFarm = farmMapper.selectTaskFarmId(taskId);
        Long owner = farmMapper.selectTaskOwnerUserId(taskId);
        boolean admin = StpUtil.hasRole(UserRoleConstants.ADMIN);
        if (owner == null || (!Objects.equals(owner, currentUserId()) && !admin)) {
            audit(storedFarm, "TASK_ACCESS", "TASK", String.valueOf(taskId), "DENY", "cross-user or unowned task id");
            throw new BusinessException(404, "处方任务不存在");
        }
        if (!Objects.equals(storedFarm, farmId)) throw new BusinessException(404, "处方任务不存在");
        if (storedFarm != null) requireAuthorizedFarm(storedFarm);
    }

    @Override
    public Long requirePlantingPlanAccess(Long planId) {
        Long farmId = farmMapper.selectPlantingPlanFarmId(planId);
        Long owner = farmMapper.selectPlantingPlanOwnerUserId(planId);
        boolean admin = StpUtil.hasRole(UserRoleConstants.ADMIN);
        if (owner == null || (!Objects.equals(owner, currentUserId()) && !admin)) {
            throw new BusinessException(404, "种植方案不存在");
        }
        if (farmId != null) requireAuthorizedFarm(farmId);
        return farmId;
    }

    @Override
    public void requirePlantingPlanSpatialEligibility(TbPlantingPlan plan) {
        if (plan == null || plan.getFarmId() == null || !"VALID".equals(plan.getScopeStatus())) {
            throw new BusinessException(409, "种植方案 Farm Scope 未解析，禁止执行");
        }
        requirePlantingPlanAccess(plan.getId());
        if (!Boolean.TRUE.equals(farmMapper.isBoundaryEligible(plan.getFarmId()))) {
            throw new BusinessException(409, "当前农场缺少有效权威边界，禁止执行");
        }
        if (!Objects.equals(boundaryHash(plan.getFarmId()), plan.getFarmScopeHash())) {
            throw new BusinessException(409, "农场边界已变化，请重新提交种植方案");
        }
        if (farmMapper.countIneligiblePlanFields(plan.getId(), plan.getFarmId()) > 0) {
            throw new BusinessException(409, "种植方案包含越权或越界田块");
        }
    }

    @Override
    public void requireTaskSpatialEligibility(BusiPrescriptionTask task) {
        if (task == null || task.getFarmId() == null) {
            throw new BusinessException(409, "任务 Farm Scope 未解析，禁止执行");
        }
        requireTaskAccess(task.getId(), task.getFarmId());
        if (!Boolean.TRUE.equals(farmMapper.isBoundaryEligible(task.getFarmId()))) {
            throw new BusinessException(409, "当前农场缺少有效权威边界，禁止空间任务");
        }
        String currentHash = boundaryHash(task.getFarmId());
        if (!StringUtils.hasText(task.getFarmScopeHash()) || !Objects.equals(currentHash, task.getFarmScopeHash())) {
            throw new BusinessException(409, "农场边界已变化，请重新提交任务");
        }
        if (farmMapper.countIneligibleTaskFields(task.getId(), task.getFarmId()) > 0) {
            throw new BusinessException(409, "任务包含越权或越界田块");
        }
        if (StringUtils.hasText(task.getAoiGeojson())) {
            String classification = safeClassify(task.getFarmId(), task.getAoiGeojson());
            if (!"WITHIN".equals(classification)) {
                throw new BusinessException(409, "任务 AOI 已不满足当前农场边界");
            }
        }
        BusiAlgorithmModeEnum mode = BusiAlgorithmModeEnum.require(task.getAlgorithmMode());
        if ((mode == BusiAlgorithmModeEnum.RGB || mode == BusiAlgorithmModeEnum.UAV_MULTISPECTRAL)
                && farmMapper.countIneligibleTaskFiles(task.getId(), task.getFarmId()) > 0) {
            throw new BusinessException(409, "影像尚未通过农场空间校验或显式裁剪");
        }
    }

    @Override
    public void revalidateTaskScopeForResult(BusiPrescriptionTask task) {
        if (task == null || task.getFarmId() == null || !"VALID".equals(task.getScopeStatus())) {
            throw new BusinessException(409, "result registration denied: unresolved Farm Scope");
        }
        if (!Boolean.TRUE.equals(farmMapper.isBoundaryEligible(task.getFarmId()))) {
            // Farm identity/authorization and a task execution scope can remain
            // valid while the authoritative Farm polygon is intentionally
            // unresolved.  Do not infer a polygon from Fields.  Revalidate the
            // persisted Field membership here; ToolEligibilityService separately
            // revalidates service-area, task-AOI, and input-footprint scope.
            if (farmMapper.countTaskFieldsInvalidWithoutFarmBoundary(task.getId(), task.getFarmId()) > 0) {
                throw new BusinessException(409, "result registration denied: field no longer in Farm Scope");
            }
            return;
        }
        if (!Objects.equals(boundaryHash(task.getFarmId()), task.getFarmScopeHash())) {
            throw new BusinessException(409, "result registration denied: Farm Boundary changed during task");
        }
        if (farmMapper.countIneligibleTaskFields(task.getId(), task.getFarmId()) > 0) {
            throw new BusinessException(409, "result registration denied: field no longer in Farm Scope");
        }
        if (StringUtils.hasText(task.getAoiGeojson())
                && !"WITHIN".equals(safeClassify(task.getFarmId(), task.getAoiGeojson()))) {
            throw new BusinessException(409, "result registration denied: AOI no longer in Farm Scope");
        }
    }

    @Override
    public SpatialScopeResultVO classifyAoi(FarmAoiScopeBO bo) {
        Long farmId = requireActiveFarm(bo.getFarmId());
        if (!Boolean.TRUE.equals(farmMapper.isBoundaryEligible(farmId))) {
            return new SpatialScopeResultVO("UNKNOWN", false, false, null, "FARM_BOUNDARY_UNRESOLVED");
        }
        String classification = safeClassify(farmId, bo.getGeojson());
        if ("WITHIN".equals(classification)) {
            return new SpatialScopeResultVO(classification, true, false, bo.getGeojson(), null);
        }
        if ("PARTIAL_OVERLAP".equals(classification)) {
            if (Boolean.TRUE.equals(bo.getClipConfirmed())) {
                String clipped = farmMapper.clipGeoJson(farmId, bo.getGeojson());
                return new SpatialScopeResultVO("WITHIN", true, false, clipped, "EXPLICIT_FARM_CLIP_APPLIED");
            }
            return new SpatialScopeResultVO(classification, false, true, null,
                    "范围超出当前农场；需明确确认按当前农场边界裁剪");
        }
        return new SpatialScopeResultVO(classification, false, false, null,
                "OUTSIDE".equals(classification) ? "范围完全位于当前农场之外" : "无法确认 CRS 或几何有效性");
    }

    @Override
    public String requireWithinOrExplicitClip(Long farmId, String geojson, boolean clipConfirmed) {
        if (!StringUtils.hasText(geojson)) return null;
        FarmAoiScopeBO bo = new FarmAoiScopeBO();
        bo.setFarmId(farmId);
        bo.setGeojson(geojson);
        bo.setClipConfirmed(clipConfirmed);
        SpatialScopeResultVO result = classifyAoi(bo);
        if (!Boolean.TRUE.equals(result.getEligible())) {
            throw new BusinessException(422, result.getReason());
        }
        return result.getScopedGeojson();
    }

    @Override public String boundaryHash(Long farmId) { return farmMapper.selectBoundaryHash(farmId); }
    @Override public Long boundaryVersion(Long farmId) { return farmMapper.selectBoundaryVersion(farmId); }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public BusiFarm createFarm(BusiFarm farm, String boundaryGeojson) {
        Long actor = currentUserId();
        farm.setId(farm.getId() == null ? IdWorker.getId() : farm.getId());
        farm.setStatus(StringUtils.hasText(farm.getStatus()) ? farm.getStatus() : "ACTIVE");
        farm.setCreateBy(String.valueOf(actor));
        farmMapper.insertWithoutBoundary(farm);
        if (StringUtils.hasText(boundaryGeojson)) {
            updateFarmBoundary(farm.getId(), boundaryGeojson, 0L);
        }
        audit(farm.getId(), "CREATE_FARM", "FARM", String.valueOf(farm.getId()), "ALLOW", "authoritative boundary supplied=" + StringUtils.hasText(boundaryGeojson));
        return farmMapper.selectById(farm.getId());
    }

    @Override
    public Map<String, Object> boundaryImpact(Long farmId) {
        Map<String, Object> impact = farmMapper.selectBoundaryImpact(farmId);
        if (impact == null || impact.isEmpty()) {
            throw new BusinessException(404, "农场不存在");
        }
        return impact;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateFarmBoundary(Long farmId, String boundaryGeojson, Long expectedBoundaryVersion) {
        if (!StringUtils.hasText(boundaryGeojson)) {
            throw new BusinessException(400, "authoritative boundary GeoJSON is required");
        }
        Long currentVersion = boundaryVersion(farmId);
        if (currentVersion == null) {
            throw new BusinessException(404, "农场不存在");
        }
        if (!Objects.equals(currentVersion, expectedBoundaryVersion)) {
            throw new BusinessException(409, "农场边界已变化，请重新预览影响后再确认");
        }
        try {
            int n = farmMapper.updateBoundary(farmId, boundaryGeojson.trim(), String.valueOf(currentUserId()));
            if (n == 0 || !Boolean.TRUE.equals(farmMapper.isBoundaryEligible(farmId))) {
                throw new BusinessException(422, "Farm Boundary 必须是有效 EPSG:4326 Polygon/MultiPolygon");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            throw new BusinessException(422, "Farm Boundary GeoJSON 无效");
        }
        audit(farmId, "UPDATE_BOUNDARY", "FARM", String.valueOf(farmId), "ALLOW", "boundary version advanced");
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void replaceUserFarms(Long userId, List<Long> farmIds) {
        if (userId == null || farmIds == null || farmIds.isEmpty()) {
            throw new BusinessException(400, "userId and farmIds are required");
        }
        userFarmMapper.delete(new LambdaQueryWrapper<SysUserFarm>().eq(SysUserFarm::getUserId, userId));
        Date now = new Date();
        for (Long farmId : farmIds.stream().distinct().toList()) {
            if (farmMapper.selectById(farmId) == null) throw new BusinessException(404, "农场不存在: " + farmId);
            SysUserFarm row = new SysUserFarm();
            row.setId(IdWorker.getId()); row.setUserId(userId); row.setFarmId(farmId);
            row.setAuthorizationRole("MEMBER"); row.setStatus("ACTIVE"); row.setCreateTime(now);
            row.setCreateBy(String.valueOf(currentUserId()));
            userFarmMapper.insert(row);
        }
        audit(null, "REPLACE_USER_FARMS", "USER", String.valueOf(userId), "ALLOW", "farmCount=" + farmIds.size());
    }

    private Long requestFarmId() {
        if (!(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attrs)) return null;
        HttpServletRequest request = attrs.getRequest();
        String raw = request.getHeader(FARM_HEADER);
        if (!StringUtils.hasText(raw)) return null;
        try { return Long.valueOf(raw.trim()); }
        catch (NumberFormatException e) { throw new BusinessException(400, "X-Farm-Id is invalid"); }
    }

    private boolean hasHttpRequestContext() {
        return RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes;
    }

    private String safeClassify(Long farmId, String geojson) {
        try {
            String value = farmMapper.classifyGeoJson(farmId, geojson);
            return StringUtils.hasText(value) ? value : "UNKNOWN";
        } catch (Exception ignored) {
            return "UNKNOWN";
        }
    }

    private void audit(Long farmId, String action, String type, String resourceId, String outcome, String detail) {
        Long principal = null;
        try { principal = StpUtil.isLogin() ? StpUtil.getLoginIdAsLong() : null; } catch (Exception ignored) { }
        auditMapper.insert(IdWorker.getId(), principal, farmId, action, type, resourceId, outcome,
                detail == null ? null : detail.substring(0, Math.min(detail.length(), 512)));
    }
}
