package com.smartrice.gis.service.busi.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFieldMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskFileMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskCreateBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskFileBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskQuery;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskField;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;
import com.smartrice.gis.models.enums.busi.BusiAlgorithmModeEnum;
import com.smartrice.gis.models.enums.busi.BusiFileRoleEnum;
import com.smartrice.gis.models.enums.busi.BusiSceneSearchStatusEnum;
import com.smartrice.gis.models.enums.busi.BusiTaskStatusEnum;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskFieldVO;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskFileVO;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;
import com.smartrice.gis.service.busi.BusiPrescriptionTaskService;
import com.smartrice.gis.service.busi.BusiTaskCleanupJobService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.constants.UserRoleConstants;
import cn.dev33.satoken.stp.StpUtil;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.Date;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Slf4j
@Service
public class BusiPrescriptionTaskServiceImpl implements BusiPrescriptionTaskService {

    @Resource
    private BusiPrescriptionTaskMapper taskMapper;

    @Resource
    private BusiPrescriptionTaskFieldMapper fieldMapper;

    @Resource
    private BusiPrescriptionTaskFileMapper fileMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private PrescriptionAlgorithmConfig prescriptionAlgorithmConfig;

    @Resource
    private BusiTaskCleanupJobService busiTaskCleanupJobService;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private SpatialServiceAreaService spatialServiceAreaService;


    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long create(BusiPrescriptionTaskCreateBO bo) {
        Long farmId = requireOptionalFarm(bo.getFarmId());
        BusiAlgorithmModeEnum.require(bo.getAlgorithmMode());
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        BusiPrescriptionTask entity = new BusiPrescriptionTask();
        entity.setTaskName(bo.getTaskName().trim());
        entity.setTaskDesc(bo.getTaskDesc() == null ? "" : bo.getTaskDesc());
        entity.setAlgorithmMode(bo.getAlgorithmMode());
        entity.setStatus(BusiTaskStatusEnum.DRAFT.getCode());
        entity.setSceneSearchStatus(BusiSceneSearchStatusEnum.IDLE.getCode());
        entity.setFieldCount(0);
        entity.setTotalArea(BigDecimal.ZERO);
        entity.setRepLocation(bo.getRepLocation() == null ? "" : bo.getRepLocation());
        entity.setAoiGeojson(spatialServiceAreaService.requireWithinOrExplicitClip(
                bo.getAoiGeojson(), Boolean.TRUE.equals(bo.getClipConfirmed())));
        entity.setFarmId(farmId);
        entity.setScopeStatus("VALID");
        if (farmId != null) {
            entity.setFarmScopeVersion(farmScopeService.boundaryVersion(farmId));
            entity.setFarmScopeHash(farmScopeService.boundaryHash(farmId));
        }
        entity.setServiceAreaCode(serviceArea.getAreaCode());
        entity.setServiceAreaVersion(serviceArea.getBoundaryVersion());
        entity.setServiceAreaHash(serviceArea.getBoundaryHash());
        entity.setOwnerUserId(farmScopeService.currentUserId());
        entity.setOwnerResolutionStatus("VERIFIED_CURRENT_PRINCIPAL");
        entity.setInputParams(writeJson(bo.getInputParams()));
        entity.setTestOnly(Boolean.TRUE.equals(bo.getTestOnly()));
        entity.setTestRunId(normalizeTestRunId(bo.getTestRunId(), entity.getTestOnly()));
        entity.setZipPackage("{}");
        entity.setArchiveManifest("{}");
        entity.setCogTransfer("{}");
        Date now = new Date();
        entity.setCreateTime(now);
        entity.setUpdateTime(now);
        taskMapper.insert(entity);
        replaceFields(entity.getId(), farmId, bo.getFieldIds());
        return entity.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void update(Long id, BusiPrescriptionTaskCreateBO bo) {
        BusiPrescriptionTask entity = requireTask(id);
        Long farmId = requireOptionalFarm(bo.getFarmId());
        if (!java.util.Objects.equals(farmId, entity.getFarmId())) {
            throw new BusinessException(409, "a task cannot be moved between farms");
        }
        if (BusiTaskStatusEnum.RUNNING.getCode().equals(entity.getStatus())) {
            throw new BusinessException(409, "运行中的任务不可修改");
        }
        BusiAlgorithmModeEnum.require(bo.getAlgorithmMode());
        entity.setTaskName(bo.getTaskName().trim());
        entity.setTaskDesc(bo.getTaskDesc() == null ? "" : bo.getTaskDesc());
        entity.setAlgorithmMode(bo.getAlgorithmMode());
        entity.setRepLocation(bo.getRepLocation() == null ? "" : bo.getRepLocation());
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        entity.setAoiGeojson(spatialServiceAreaService.requireWithinOrExplicitClip(
                bo.getAoiGeojson(), Boolean.TRUE.equals(bo.getClipConfirmed())));
        if (farmId != null) {
            entity.setFarmScopeVersion(farmScopeService.boundaryVersion(farmId));
            entity.setFarmScopeHash(farmScopeService.boundaryHash(farmId));
        }
        entity.setServiceAreaCode(serviceArea.getAreaCode());
        entity.setServiceAreaVersion(serviceArea.getBoundaryVersion());
        entity.setServiceAreaHash(serviceArea.getBoundaryHash());
        entity.setInputParams(writeJson(bo.getInputParams()));
        if (bo.getTestOnly() != null) {
            entity.setTestOnly(Boolean.TRUE.equals(bo.getTestOnly()));
            entity.setTestRunId(normalizeTestRunId(bo.getTestRunId(), entity.getTestOnly()));
        }
        entity.setUpdateTime(new Date());
        taskMapper.updateById(entity);
        replaceFields(id, farmId, bo.getFieldIds());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        BusiPrescriptionTask entity = requireTask(id);
        if (BusiTaskStatusEnum.RUNNING.getCode().equals(entity.getStatus())) {
            throw new BusinessException(409, "运行中的任务不可删除");
        }
        log.info("busi 处方任务删除开始（异步清理） taskId={} mode={} status={}",
                id, entity.getAlgorithmMode(), entity.getStatus());

        String uploadTempDir = prescriptionAlgorithmConfig == null
                ? null
                : prescriptionAlgorithmConfig.getUploadTempDir();
        Long jobId = busiTaskCleanupJobService.enqueueFromTask(entity, uploadTempDir);

        fieldMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskField>()
                .eq(BusiPrescriptionTaskField::getTaskId, id));
        fileMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, id));
        taskMapper.deleteById(id);

        log.info("busi 处方任务已删库并入队清理 jobId={} taskId={}", jobId, id);
    }

    @Override
    public BusiPrescriptionTaskVO getById(Long id) {
        BusiPrescriptionTask entity = requireTask(id);
        BusiPrescriptionTaskVO vo = toVo(entity);
        List<BusiPrescriptionTaskFileVO> files = listFiles(id);
        vo.setFields(listFields(id));
        vo.setFiles(files);
        vo.setHasInputImage(files.stream().anyMatch(f ->
                BusiFileRoleEnum.IMAGE.getCode().equals(f.getFileRole())));
        return vo;
    }

    @Override
    public PageResult<BusiPrescriptionTaskVO> page(BusiPrescriptionTaskQuery query) {
        Long farmId = query == null ? null : query.getFarmId();
        if (farmId != null) farmScopeService.requireAuthorizedFarm(farmId);
        LambdaQueryWrapper<BusiPrescriptionTask> qw = new LambdaQueryWrapper<>();
        if (farmId != null) qw.eq(BusiPrescriptionTask::getFarmId, farmId);
        if (!isAdmin()) {
            qw.eq(BusiPrescriptionTask::getOwnerUserId, farmScopeService.currentUserId());
        }
        qw.isNotNull(BusiPrescriptionTask::getOwnerUserId)
                .ne(BusiPrescriptionTask::getOwnerResolutionStatus, "UNRESOLVED_LEGACY");
        qw.eq(BusiPrescriptionTask::getScopeStatus, "VALID");
        if (query == null || !Boolean.TRUE.equals(query.getIncludeTestOnly())) {
            qw.eq(BusiPrescriptionTask::getTestOnly, false);
        }
        if (query != null && StringUtils.hasText(query.getTaskName())) {
            qw.like(BusiPrescriptionTask::getTaskName, query.getTaskName().trim());
        }
        if (query != null && StringUtils.hasText(query.getStatus())) {
            BusiTaskStatusEnum.require(query.getStatus());
            qw.eq(BusiPrescriptionTask::getStatus, query.getStatus());
        }
        if (query != null && StringUtils.hasText(query.getAlgorithmMode())) {
            BusiAlgorithmModeEnum.require(query.getAlgorithmMode());
            qw.eq(BusiPrescriptionTask::getAlgorithmMode, query.getAlgorithmMode());
        }
        qw.orderByDesc(BusiPrescriptionTask::getCreateTime);
        int pageNum = query == null || query.getPageNum() == null || query.getPageNum() < 1 ? 1 : query.getPageNum();
        int pageSize = query == null || query.getPageSize() == null || query.getPageSize() < 1 ? 10 : query.getPageSize();
        Page<BusiPrescriptionTask> page = taskMapper.selectPage(new Page<>(pageNum, pageSize), qw);
        List<BusiPrescriptionTaskVO> rows = page.getRecords().stream().map(this::toVo).collect(Collectors.toList());
        return PageResult.success(rows, page.getTotal());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long addFile(Long taskId, BusiPrescriptionTaskFileBO bo) {
        requireTask(taskId);
        BusiFileRoleEnum.require(bo.getFileRole());
        BusiPrescriptionTaskFile file = new BusiPrescriptionTaskFile();
        file.setTaskId(taskId);
        farmScopeService.requireTaskAccess(taskId);
        file.setFarmId(taskMapper.selectById(taskId).getFarmId());
        file.setScopeStatus("UNRESOLVED");
        file.setFileRole(bo.getFileRole());
        file.setOriginalName(bo.getOriginalName());
        file.setStoragePath(bo.getStoragePath());
        file.setFileSize(bo.getFileSize() == null ? 0L : bo.getFileSize());
        file.setMimeType(bo.getMimeType() == null ? "" : bo.getMimeType());
        Date now = new Date();
        file.setCreateTime(now);
        file.setUpdateTime(now);
        fileMapper.insert(file);
        return file.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void removeFile(Long taskId, Long fileId) {
        requireTask(taskId);
        int n = fileMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                .eq(BusiPrescriptionTaskFile::getId, fileId));
        if (n == 0) {
            throw new BusinessException(404, "文件不存在");
        }
    }

    private BusiPrescriptionTask requireTask(Long id) {
        BusiPrescriptionTask entity = taskMapper.selectById(id);
        if (entity == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        farmScopeService.requireTaskAccess(id, entity.getFarmId());
        return entity;
    }

    private void replaceFields(Long taskId, Long farmId, List<String> fieldIds) {
        fieldMapper.delete(new LambdaQueryWrapper<BusiPrescriptionTaskField>()
                .eq(BusiPrescriptionTaskField::getTaskId, taskId));
        if (fieldIds == null || fieldIds.isEmpty()) {
            BusiPrescriptionTask patch = new BusiPrescriptionTask();
            patch.setId(taskId);
            patch.setFieldCount(0);
            patch.setUpdateTime(new Date());
            taskMapper.updateById(patch);
            return;
        }
        int sort = 0;
        Date now = new Date();
        for (String fieldIdText : fieldIds) {
            if (!StringUtils.hasText(fieldIdText)) {
                continue;
            }
            Long fieldId = Long.valueOf(fieldIdText.trim());
            farmScopeService.requireFieldAccess(farmId, fieldId);
            BusiPrescriptionTaskField row = new BusiPrescriptionTaskField();
            row.setTaskId(taskId);
            row.setFieldId(fieldId);
            row.setFieldName("");
            row.setFieldCode("");
            row.setCropType("");
            row.setArea(BigDecimal.ZERO);
            row.setSort(sort++);
            row.setCreateTime(now);
            row.setUpdateTime(now);
            fieldMapper.insert(row);
        }
        BusiPrescriptionTask patch = new BusiPrescriptionTask();
        patch.setId(taskId);
        patch.setFieldCount(sort);
        patch.setUpdateTime(now);
        taskMapper.updateById(patch);
    }

    private List<BusiPrescriptionTaskFieldVO> listFields(Long taskId) {
        List<BusiPrescriptionTaskField> rows = fieldMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTaskField>()
                        .eq(BusiPrescriptionTaskField::getTaskId, taskId)
                        .orderByAsc(BusiPrescriptionTaskField::getSort));
        if (rows == null || rows.isEmpty()) {
            return Collections.emptyList();
        }
        return rows.stream().map(r -> {
            BusiPrescriptionTaskFieldVO vo = new BusiPrescriptionTaskFieldVO();
            BeanUtils.copyProperties(r, vo);
            return vo;
        }).collect(Collectors.toList());
    }

    private List<BusiPrescriptionTaskFileVO> listFiles(Long taskId) {
        List<BusiPrescriptionTaskFile> rows = fileMapper.selectList(
                new LambdaQueryWrapper<BusiPrescriptionTaskFile>()
                        .eq(BusiPrescriptionTaskFile::getTaskId, taskId)
                        .orderByAsc(BusiPrescriptionTaskFile::getCreateTime));
        if (rows == null || rows.isEmpty()) {
            return Collections.emptyList();
        }
        return rows.stream().map(r -> {
            BusiPrescriptionTaskFileVO vo = new BusiPrescriptionTaskFileVO();
            BeanUtils.copyProperties(r, vo);
            return vo;
        }).collect(Collectors.toList());
    }

    private BusiPrescriptionTaskVO toVo(BusiPrescriptionTask entity) {
        BusiPrescriptionTaskVO vo = new BusiPrescriptionTaskVO();
        BeanUtils.copyProperties(entity, vo);
        vo.setInputParams(readJsonMap(entity.getInputParams()));
        vo.setArtifactManifest(scopeManifestUrls(entity.getId(), readJsonMap(entity.getArtifactManifest())));
        Map<String, Object> resultSummary = readJsonMap(entity.getResultSummary());
        Map<String, Object> resultJson = readJsonMap(entity.getResultJson());
        vo.setResultSummary(resultSummary);
        vo.setResultJson(resultJson);
        fillScientificValidity(vo, resultSummary, resultJson);
        fillZipPackageStatus(vo, entity.getZipPackage());
        return vo;
    }

    @SuppressWarnings("unchecked")
    private void fillScientificValidity(BusiPrescriptionTaskVO vo,
                                        Map<String, Object> resultSummary,
                                        Map<String, Object> resultJson) {
        Object raw = resultSummary == null ? null : resultSummary.get("scientific_validity");
        if (!(raw instanceof Map<?, ?>) && resultJson != null) {
            raw = resultJson.get("scientific_validity");
        }
        if (!(raw instanceof Map<?, ?> map)) {
            return;
        }
        Map<String, Object> validity = new LinkedHashMap<>((Map<String, Object>) map);
        vo.setScientificValidity(validity);
        vo.setRecomputeRequired(Boolean.TRUE.equals(validity.get("recompute_required")));
        Object commit = validity.get("algorithm_source_commit");
        if (commit != null) {
            vo.setAlgorithmSourceCommit(String.valueOf(commit));
        }
    }

    @SuppressWarnings("unchecked")
    private void fillZipPackageStatus(BusiPrescriptionTaskVO vo, String zipPackageJson) {
        Map<String, Object> root = readJsonMap(zipPackageJson);
        Object zipObj = root.get("zip");
        if (!(zipObj instanceof Map<?, ?> zip)) {
            vo.setZipPackageStatus("missing");
            return;
        }
        Map<String, Object> node = (Map<String, Object>) zip;
        Object status = node.get("status");
        vo.setZipPackageStatus(status == null ? "missing" : String.valueOf(status));
        Object err = node.get("errorMessage");
        if (err == null) {
            err = node.get("error_message");
        }
        if (err != null) {
            vo.setZipPackageError(String.valueOf(err));
        }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> readJsonMap(String raw) {
        if (!StringUtils.hasText(raw)) {
            return Collections.emptyMap();
        }
        try {
            Object parsed = objectMapper.readValue(raw, Object.class);
            if (parsed instanceof Map<?, ?> map) {
                return (Map<String, Object>) map;
            }
            return Collections.emptyMap();
        } catch (Exception e) {
            return Collections.emptyMap();
        }
    }

    private Long requireOptionalFarm(Long farmId) {
        if (farmId == null) return null;
        farmScopeService.requireAuthorizedFarm(farmId);
        return farmId;
    }

    private boolean isAdmin() {
        try { return StpUtil.hasRole(UserRoleConstants.ADMIN); }
        catch (Exception ignored) { return false; }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> scopeManifestUrls(Long taskId, Map<String, Object> manifest) {
        if (manifest == null || manifest.isEmpty()) return manifest;
        Map<String, Object> copy = new LinkedHashMap<>(manifest);
        String gated = "/api/business/busi/prescription-task/" + taskId + "/map/wms";
        Object services = copy.get("mapServices");
        if (!(services instanceof List<?>)) services = copy.get("map_services");
        if (services instanceof List<?> list) {
            List<Object> scoped = new ArrayList<>();
            for (Object item : list) {
                if (item instanceof Map<?, ?> map) scoped.add(scopeWmsNode((Map<String, Object>) map, gated));
                else scoped.add(item);
            }
            if (copy.containsKey("mapServices")) copy.put("mapServices", scoped);
            if (copy.containsKey("map_services")) copy.put("map_services", scoped);
        }
        Object single = copy.get("mapService");
        if (single instanceof Map<?, ?> map) copy.put("mapService", scopeWmsNode((Map<String, Object>) map, gated));
        if (copy.containsKey("wmsUrl")) copy.put("wmsUrl", gated);
        if (copy.containsKey("wms_url")) copy.put("wms_url", gated);
        return copy;
    }

    private Map<String, Object> scopeWmsNode(Map<String, Object> source, String gated) {
        Map<String, Object> copy = new LinkedHashMap<>(source);
        if (copy.containsKey("wmsUrl")) copy.put("wmsUrl", gated);
        if (copy.containsKey("wms_url")) copy.put("wms_url", gated);
        return copy;
    }

    private String writeJson(Object value) {
        if (value == null) {
            return "{}";
        }
        try {
            return objectMapper.writeValueAsString(value);
        } catch (Exception e) {
            throw new BusinessException(400, "inputParams 非法 JSON");
        }
    }

    private String normalizeTestRunId(String value, Boolean testOnly) {
        if (!Boolean.TRUE.equals(testOnly)) {
            return null;
        }
        if (!StringUtils.hasText(value)) {
            throw new BusinessException(400, "TEST_ONLY task requires testRunId");
        }
        String normalized = value.trim();
        if (!normalized.matches("[a-z0-9][a-z0-9-]{5,127}")) {
            throw new BusinessException(400, "testRunId must match [a-z0-9][a-z0-9-]{5,127}");
        }
        return normalized;
    }
}
