package com.smartrice.gis.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.PrescriptionTaskFieldMapper;
import com.smartrice.gis.mapper.PrescriptionTaskMapper;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.prescription.PrescriptionTaskBO;
import com.smartrice.gis.models.bo.prescription.PrescriptionTaskQuery;
import com.smartrice.gis.models.domain.TbPrescriptionTask;
import com.smartrice.gis.models.domain.TbPrescriptionTaskField;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.enums.PrescriptionAlgorithmModeEnum;
import com.smartrice.gis.models.enums.PrescriptionTaskStatusEnum;
import com.smartrice.gis.models.vo.PrescriptionTaskFieldVO;
import com.smartrice.gis.models.vo.PrescriptionTaskVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.service.CogTransferTaskService;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.PrescriptionArchiveTaskService;
import com.smartrice.gis.service.PrescriptionArtifactPackageService;
import com.smartrice.gis.service.PrescriptionChunkUploadService;
import com.smartrice.gis.service.PrescriptionTaskFileService;
import com.smartrice.gis.service.PrescriptionTaskService;
import com.smartrice.gis.service.RustFsObjectService;
import com.smartrice.gis.service.SpatialServiceAreaService;
import com.smartrice.gis.models.vo.SpatialServiceAreaVO;
import com.smartrice.gis.models.domain.TbPrescriptionArchiveTask;
import com.smartrice.gis.models.domain.TbPrescriptionArtifactPackage;
import com.smartrice.gis.service.prescription.PrescriptionAlgorithmRunCleanupHelper;
import com.smartrice.gis.service.prescription.PrescriptionArtifactStorageHelper;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.beans.BeanUtils;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

@Slf4j
@Service
public class PrescriptionTaskServiceImpl extends ServiceImpl<PrescriptionTaskMapper, TbPrescriptionTask>
        implements PrescriptionTaskService {

    @Resource
    private PrescriptionTaskFieldMapper prescriptionTaskFieldMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Resource(name = "prescriptionSatelliteWebClient")
    private WebClient prescriptionSatelliteWebClient;

    @Resource(name = "prescriptionRgbWebClient")
    private WebClient prescriptionRgbWebClient;

    @Resource
    private PrescriptionTaskFileService prescriptionTaskFileService;

    @Resource
    private PrescriptionChunkUploadService prescriptionChunkUploadService;

    @Resource
    private PrescriptionArchiveTaskService prescriptionArchiveTaskService;

    @Resource
    private CogTransferTaskService cogTransferTaskService;

    @Resource
    private PrescriptionArtifactPackageService prescriptionArtifactPackageService;

    @Resource
    private FarmScopeService farmScopeService;

    @Resource
    private SpatialServiceAreaService spatialServiceAreaService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long createPrescriptionTask(PrescriptionTaskBO bo) {
        validateAlgorithmMode(bo.getAlgorithmMode());
        validateSatelliteAoi(bo);
        TbPrescriptionTask entity = buildTaskEntity(bo, new TbPrescriptionTask());
        entity.setStatus(PrescriptionTaskStatusEnum.DRAFT.getCode());
        entity.setSceneSearchStatus("idle");
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
        saveTaskFields(entity.getId(), bo.getFieldIds());
        updateAoiGeomIfPresent(entity.getId(), bo.getAoiGeojson());
        return entity.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updatePrescriptionTask(PrescriptionTaskBO bo) {
        validateAlgorithmMode(bo.getAlgorithmMode());
        validateSatelliteAoi(bo);
        TbPrescriptionTask entity = requireEditableTask(bo.getId());
        buildTaskEntity(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
        prescriptionTaskFieldMapper.deleteByTaskId(entity.getId());
        saveTaskFields(entity.getId(), bo.getFieldIds());
        updateAoiGeomIfPresent(entity.getId(), bo.getAoiGeojson());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void deletePrescriptionTask(Long id) {
        TbPrescriptionTask entity = this.getById(id);
        if (entity == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        if (!PrescriptionTaskStatusEnum.isDeletable(entity.getStatus())) {
            throw new BusinessException(400, "生成中的任务不可删除");
        }
        // 删除编排：外部资源 best-effort → 再删库（失败不阻断删库，写汇总日志）
        log.info("处方任务删除开始 taskId={} mode={} status={}",
                id, entity.getAlgorithmMode(), entity.getStatus());

        prescriptionChunkUploadService.abortActiveUploadIfPresent(id);

        PrescriptionArtifactStorageHelper.CleanupSummary artifactCleanup =
                PrescriptionArtifactStorageHelper.deleteUploadedObjects(
                        rustFsObjectService, entity.getArtifactManifest(), objectMapper, id);

        PrescriptionAlgorithmRunCleanupHelper.CleanupSummary runCleanup =
                PrescriptionAlgorithmRunCleanupHelper.deleteAlgorithmRunBestEffort(
                        prescriptionSatelliteWebClient,
                        prescriptionRgbWebClient,
                        entity.getAlgorithmMode(),
                        entity.getAlgorithmTaskId(),
                        entity.getArtifactManifest(),
                        entity.getResultJson(),
                        objectMapper,
                        id);

        prescriptionTaskFileService.deleteByTaskId(id);
        prescriptionTaskFieldMapper.deleteByTaskId(id);
        prescriptionArchiveTaskService.deleteByTaskId(id);
        cogTransferTaskService.deleteByTaskId(id);
        try {
            prescriptionArtifactPackageService.deleteByTaskId(id);
        } catch (Exception e) {
            log.warn("operation=PRESCRIPTION_ARTIFACT_CLEANUP outcome=FAILED taskId={} errorClass={}",
                    id, e.getClass().getSimpleName());
        }
        this.removeById(id);

        log.info("处方任务删除完成 taskId={} artifactDeleted={} artifactFailed={} runDeleted={} runFailed={}",
                id,
                artifactCleanup.deletedKeys.size(),
                artifactCleanup.failedKeys.size(),
                runCleanup.deletedRunIds.size(),
                runCleanup.failedRunIds.size());
        if (artifactCleanup.hasFailures() || runCleanup.hasFailures()) {
            log.warn("处方任务删除存在外部清理失败项 taskId={} artifactFailedKeys={} runFailedIds={}",
                    id, artifactCleanup.failedKeys, runCleanup.failedRunIds);
        }
    }

    @Override
    public PrescriptionTaskVO getDetailById(Long id) {
        TbPrescriptionTask entity = this.getById(id);
        if (entity == null) {
            return null;
        }
        PrescriptionTaskVO vo = toVo(entity);
        vo.setFields(loadTaskFieldVoList(id));
        vo.setHasInputImage(prescriptionTaskFileService.hasInputImage(id));
        fillZipPackageStatus(vo);
        fillArchiveStatus(vo, id);
        return vo;
    }

    @Override
    public PageResult<PrescriptionTaskVO> listByPage(PrescriptionTaskQuery query) {
        int pageNum = query == null || query.getPageNum() == null ? 1 : query.getPageNum();
        int pageSize = query == null || query.getPageSize() == null ? 10 : query.getPageSize();
        Page<TbPrescriptionTask> page = new Page<>(pageNum, pageSize);
        Page<TbPrescriptionTask> pageInfo = this.page(page, buildListWrapper(query));
        List<PrescriptionTaskVO> rows = getVoList(pageInfo.getRecords());
        return PageResult.success(rows, pageInfo.getTotal());
    }

    @Override
    public List<ScreenSoilFieldVO> queryFieldsByBbox(BboxFieldQuery query) {
        validateBbox(query);
        Long farmId = farmScopeService.requireActiveFarm(null);
        SpatialServiceAreaVO serviceArea = spatialServiceAreaService.requireAuthoritativeArea();
        List<ScreenSoilFieldVO> candidates = this.baseMapper.selectFieldsByBbox(
                farmId,
                serviceArea.getAreaCode(),
                query.getMinLng().doubleValue(),
                query.getMinLat().doubleValue(),
                query.getMaxLng().doubleValue(),
                query.getMaxLat().doubleValue());
        return candidates.stream().filter(field -> canAccessField(farmId, field.getId())).toList();
    }

    @Override
    public Map<String, Object> buildAoiFromFields(List<Long> fieldIds) {
        List<Long> normalized = normalizeFieldIdsOptional(fieldIds);
        if (normalized.isEmpty()) {
            throw new BusinessException(400, "请至少选择一个田块");
        }
        Long farmId = farmScopeService.requireActiveFarm(null);
        String serviceAreaCode = spatialServiceAreaService.requireAuthoritativeArea().getAreaCode();
        loadFieldCentroidsIfPresent(farmId, normalized);
        String aoiGeojson;
        try {
            aoiGeojson = this.baseMapper.selectUnionAoiGeojsonByFieldIds(
                    farmId, serviceAreaCode, normalized);
        } catch (Exception e) {
            if (isTopologyUnionFailure(e)) {
                throw new BusinessException(400, "选中田块几何存在拓扑问题，无法合并 AOI，请减少田块数量或联系管理员修复图斑");
            }
            throw e;
        }
        if (!StringUtils.hasText(aoiGeojson)) {
            throw new BusinessException(400, "无法由选中田块生成 AOI");
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("aoiGeojson", aoiGeojson);
        result.put("fieldIds", normalized);
        return result;
    }

    private void validateBbox(BboxFieldQuery query) {
        if (query.getMinLng().compareTo(query.getMaxLng()) >= 0
                || query.getMinLat().compareTo(query.getMaxLat()) >= 0) {
            throw new BusinessException(400, "框选范围无效");
        }
    }

    private TbPrescriptionTask buildTaskEntity(PrescriptionTaskBO bo, TbPrescriptionTask entity) {
        List<Long> fieldIds = normalizeFieldIdsOptional(bo.getFieldIds());
        Long farmId = farmScopeService.requireActiveFarm(null);
        List<SoilFieldCentroidDTO> fields = loadFieldCentroidsIfPresent(farmId, fieldIds);

        entity.setTaskName(bo.getTaskName().trim());
        entity.setTaskDesc(StringUtils.hasText(bo.getTaskDesc()) ? bo.getTaskDesc().trim() : "");
        entity.setAlgorithmMode(bo.getAlgorithmMode().trim());
        entity.setFieldCount(fields.size());
        entity.setTotalArea(sumArea(fields));
        entity.setRepLocation(buildRepLocation(fields));
        entity.setInputParams(writeJson(bo.getInputParams()));
        if (StringUtils.hasText(bo.getAoiGeojson())) {
            entity.setAoiGeojson(bo.getAoiGeojson().trim());
        }
        if (StringUtils.hasText(bo.getRemark())) {
            entity.setRemark(bo.getRemark().trim());
        }
        return entity;
    }

    private void saveTaskFields(Long taskId, List<Long> fieldIds) {
        List<Long> normalized = normalizeFieldIdsOptional(fieldIds);
        if (normalized.isEmpty()) {
            return;
        }
        Long farmId = farmScopeService.requireActiveFarm(null);
        List<SoilFieldCentroidDTO> fields = loadFieldCentroidsIfPresent(farmId, normalized);
        Date now = new Date();
        int sort = 0;
        for (SoilFieldCentroidDTO field : fields) {
            TbPrescriptionTaskField rel = new TbPrescriptionTaskField();
            rel.setTaskId(taskId);
            rel.setFieldId(field.getId());
            rel.setFieldName(field.getName());
            rel.setFieldCode(field.getCode());
            rel.setCropType(field.getCropType());
            rel.setArea(field.getArea() == null ? BigDecimal.ZERO : field.getArea());
            rel.setSort(sort++);
            rel.setCreateTime(now);
            rel.setUpdateTime(now);
            prescriptionTaskFieldMapper.insert(rel);
        }
    }

    private List<SoilFieldCentroidDTO> loadFieldCentroidsIfPresent(Long farmId, List<Long> fieldIds) {
        if (fieldIds == null || fieldIds.isEmpty()) {
            return Collections.emptyList();
        }
        for (Long fieldId : fieldIds) {
            farmScopeService.requireFieldAccess(farmId, fieldId);
            spatialServiceAreaService.requireFieldWithin(fieldId);
        }
        String serviceAreaCode = spatialServiceAreaService.requireAuthoritativeArea().getAreaCode();
        List<SoilFieldCentroidDTO> fields = this.baseMapper.selectFieldCentroidsByIds(
                farmId, serviceAreaCode, fieldIds);
        if (fields == null || fields.size() != fieldIds.size()) {
            throw new BusinessException(400, "存在无效田块，请重新选择");
        }
        Map<Long, SoilFieldCentroidDTO> map = fields.stream()
                .collect(Collectors.toMap(SoilFieldCentroidDTO::getId, f -> f, (a, b) -> a, LinkedHashMap::new));
        List<SoilFieldCentroidDTO> ordered = new ArrayList<>();
        for (Long fieldId : fieldIds) {
            SoilFieldCentroidDTO item = map.get(fieldId);
            if (item != null) {
                ordered.add(item);
            }
        }
        return ordered;
    }

    private boolean canAccessField(Long farmId, Long fieldId) {
        try {
            farmScopeService.requireFieldAccess(farmId, fieldId);
            return true;
        } catch (BusinessException denied) {
            return false;
        }
    }

    private String buildRepLocation(List<SoilFieldCentroidDTO> fields) {
        if (fields.isEmpty()) {
            return "";
        }
        if (fields.size() <= 3) {
            return fields.stream()
                    .map(SoilFieldCentroidDTO::getName)
                    .filter(StringUtils::hasText)
                    .collect(Collectors.joining("、"));
        }
        String prefix = fields.stream().limit(3)
                .map(SoilFieldCentroidDTO::getName)
                .filter(StringUtils::hasText)
                .collect(Collectors.joining("、"));
        return prefix + " 等" + fields.size() + "块田";
    }

    private BigDecimal sumArea(List<SoilFieldCentroidDTO> fields) {
        return fields.stream()
                .map(f -> f.getArea() == null ? BigDecimal.ZERO : f.getArea())
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private List<Long> normalizeFieldIdsOptional(List<Long> fieldIds) {
        if (fieldIds == null || fieldIds.isEmpty()) {
            return Collections.emptyList();
        }
        return fieldIds.stream().filter(Objects::nonNull).distinct().collect(Collectors.toList());
    }

    private boolean isTopologyUnionFailure(Throwable throwable) {
        Throwable current = throwable;
        while (current != null) {
            String message = current.getMessage();
            if (message != null) {
                String lower = message.toLowerCase();
                if (lower.contains("topologyexception")
                        || lower.contains("side location conflict")
                        || lower.contains("lwgeom_unaryunion")
                        || lower.contains("invalid geometry")) {
                    return true;
                }
            }
            current = current.getCause();
        }
        return false;
    }

    private TbPrescriptionTask requireEditableTask(Long id) {
        TbPrescriptionTask entity = this.getById(id);
        if (entity == null) {
            throw new BusinessException(404, "处方任务不存在");
        }
        if (!PrescriptionTaskStatusEnum.isEditable(entity.getStatus())) {
            throw new BusinessException(400, "当前状态不可编辑");
        }
        return entity;
    }

    private void validateAlgorithmMode(String algorithmMode) {
        if (!PrescriptionAlgorithmModeEnum.isValid(algorithmMode)) {
            throw new BusinessException(400, "无效的算法模式");
        }
    }

    private void validateSatelliteAoi(PrescriptionTaskBO bo) {
        if (!PrescriptionAlgorithmModeEnum.SATELLITE.getCode().equals(bo.getAlgorithmMode())) {
            return;
        }
        boolean hasAoi = StringUtils.hasText(bo.getAoiGeojson());
        boolean hasFields = bo.getFieldIds() != null && !bo.getFieldIds().isEmpty();
        if (!hasAoi && !hasFields) {
            throw new BusinessException(400, "卫星模式请提供 AOI 或选中田块");
        }
    }

    private void updateAoiGeomIfPresent(Long taskId, String aoiGeojson) {
        if (StringUtils.hasText(aoiGeojson)) {
            this.baseMapper.updateAoiGeom(taskId, aoiGeojson.trim());
        }
    }

    private List<PrescriptionTaskFieldVO> loadTaskFieldVoList(Long taskId) {
        LambdaQueryWrapper<TbPrescriptionTaskField> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(TbPrescriptionTaskField::getTaskId, taskId)
                .orderByAsc(TbPrescriptionTaskField::getSort);
        return prescriptionTaskFieldMapper.selectList(wrapper).stream().map(item -> {
            PrescriptionTaskFieldVO vo = new PrescriptionTaskFieldVO();
            vo.setId(item.getId());
            vo.setFieldId(item.getFieldId());
            vo.setFieldName(item.getFieldName());
            vo.setFieldCode(item.getFieldCode());
            vo.setCropType(item.getCropType());
            vo.setArea(item.getArea());
            vo.setSort(item.getSort());
            return vo;
        }).toList();
    }

    private LambdaQueryWrapper<TbPrescriptionTask> buildListWrapper(PrescriptionTaskQuery query) {
        LambdaQueryWrapper<TbPrescriptionTask> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper.orderByDesc(TbPrescriptionTask::getCreateTime);
        }
        wrapper.like(StringUtils.hasText(query.getTaskName()), TbPrescriptionTask::getTaskName, query.getTaskName());
        wrapper.eq(StringUtils.hasText(query.getStatus()), TbPrescriptionTask::getStatus, query.getStatus());
        wrapper.eq(StringUtils.hasText(query.getAlgorithmMode()), TbPrescriptionTask::getAlgorithmMode, query.getAlgorithmMode());
        wrapper.ge(query.getCreateTimeStart() != null, TbPrescriptionTask::getCreateTime, query.getCreateTimeStart());
        wrapper.le(query.getCreateTimeEnd() != null, TbPrescriptionTask::getCreateTime, query.getCreateTimeEnd());
        wrapper.orderByDesc(TbPrescriptionTask::getCreateTime);
        return wrapper;
    }

    private PrescriptionTaskVO toVo(TbPrescriptionTask entity) {
        PrescriptionTaskVO vo = new PrescriptionTaskVO();
        BeanUtils.copyProperties(entity, vo,
                "inputParams", "resultSummary", "resultJson", "artifactManifest", "candidateScenes");
        PrescriptionTaskStatusEnum statusEnum = PrescriptionTaskStatusEnum.fromCode(entity.getStatus());
        vo.setStatusLabel(statusEnum == null ? entity.getStatus() : statusEnum.getLabel());
        PrescriptionAlgorithmModeEnum modeEnum = PrescriptionAlgorithmModeEnum.fromCode(entity.getAlgorithmMode());
        vo.setAlgorithmModeLabel(modeEnum == null ? entity.getAlgorithmMode() : modeEnum.getLabel());
        vo.setInputParams(readJsonMap(entity.getInputParams()));
        vo.setResultSummary(readJsonMap(entity.getResultSummary()));
        vo.setResultJson(readJsonMap(entity.getResultJson()));
        vo.setArtifactManifest(readJsonMap(entity.getArtifactManifest()));
        vo.setCandidateScenes(readJsonList(entity.getCandidateScenes()));
        return vo;
    }

    private String writeJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value == null ? Collections.emptyMap() : value);
        } catch (JsonProcessingException e) {
            throw new BusinessException(400, "参数 JSON 格式无效");
        }
    }

    private Map<String, Object> readJsonMap(String json) {
        if (!StringUtils.hasText(json)) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (JsonProcessingException e) {
            return null;
        }
    }

    private List<Map<String, Object>> readJsonList(String json) {
        if (!StringUtils.hasText(json)) {
            return null;
        }
        try {
            return objectMapper.readValue(json, new TypeReference<>() {
            });
        } catch (JsonProcessingException e) {
            return null;
        }
    }

    @Override
    public PrescriptionTaskVO getVO(TbPrescriptionTask source) {
        return source == null ? null : toVo(source);
    }

    @Override
    public List<PrescriptionTaskVO> getVoList(List<TbPrescriptionTask> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        List<PrescriptionTaskVO> rows = sourceList.stream().map(this::toVo).toList();
        for (PrescriptionTaskVO vo : rows) {
            fillZipPackageStatus(vo);
            fillArchiveStatus(vo, vo.getId());
        }
        return rows;
    }

    private void fillZipPackageStatus(PrescriptionTaskVO vo) {
        if (vo == null || vo.getId() == null) {
            return;
        }
        try {
            TbPrescriptionArtifactPackage pkg = prescriptionArtifactPackageService.findZip(vo.getId());
            if (pkg == null) {
                vo.setZipPackageStatus("missing");
                return;
            }
            vo.setZipPackageStatus(pkg.getStatus());
            vo.setZipPackageError(pkg.getErrorMessage());
        } catch (Exception e) {
            log.debug("operation=ZIP_STATUS_ENRICH outcome=FAILED taskId={} errorClass={}",
                    vo.getId(), e.getClass().getSimpleName());
            vo.setZipPackageStatus("missing");
        }
    }

    @SuppressWarnings("unchecked")
    private void fillArchiveStatus(PrescriptionTaskVO vo, Long taskId) {
        if (vo == null || taskId == null) {
            return;
        }
        try {
            Map<String, Object> summary = prescriptionArchiveTaskService.summary(taskId);
            String status = summary == null ? "none" : String.valueOf(summary.getOrDefault("archiveStatus", "none"));
            vo.setArchiveStatus(status);
            if (summary != null && summary.get("items") instanceof List<?> items) {
                for (Object item : items) {
                    if (item instanceof TbPrescriptionArchiveTask archive
                            && "failed".equals(archive.getStatus())) {
                        vo.setArchiveError(StringUtils.hasText(archive.getErrorMessage())
                                ? archive.getErrorMessage()
                                : "存在归档失败项，请到运维页面重试");
                        break;
                    }
                }
            }
        } catch (Exception e) {
            log.debug("operation=ARCHIVE_STATUS_ENRICH outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
            vo.setArchiveStatus("none");
        }
    }
}
