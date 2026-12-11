package com.smartrice.gis.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.TbPrescriptionArtifactPackage;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.PrescriptionArtifactPackageService;
import com.smartrice.gis.service.RustFsObjectService;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.util.Date;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * ZIP 账本只读：解析 {@code busi_prescription_task.zip_package} JSONB（方案① cutover）。
 * {@link TbPrescriptionArtifactPackage} 仅作 DTO，不再访问旧表。
 */
@Slf4j
@Service
public class PrescriptionArtifactPackageServiceImpl implements PrescriptionArtifactPackageService {

    @Resource
    private BusiPrescriptionTaskMapper busiPrescriptionTaskMapper;

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private RustFsObjectService rustFsObjectService;

    @Override
    public TbPrescriptionArtifactPackage findByTaskAndType(Long prescriptionTaskId, String artifactType) {
        if (prescriptionTaskId == null || !StringUtils.hasText(artifactType)) {
            return null;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            return null;
        }
        Map<String, Object> root = parseZipPackage(busi.getZipPackage());
        if (root.isEmpty()) {
            return null;
        }
        Map<String, Object> node = resolveArtifactNode(root, artifactType.trim());
        if (node == null || node.isEmpty()) {
            return null;
        }
        return toDto(prescriptionTaskId, artifactType.trim(), node);
    }

    @Override
    public TbPrescriptionArtifactPackage findZip(Long prescriptionTaskId) {
        return findByTaskAndType(prescriptionTaskId, ARTIFACT_TYPE_ZIP);
    }

    @Override
    public TbPrescriptionArtifactPackage requireReadyZip(Long prescriptionTaskId) {
        TbPrescriptionArtifactPackage pkg = findZip(prescriptionTaskId);
        if (pkg == null) {
            throw new BusinessException(404, "ZIP 尚未生成，请稍后重试");
        }
        String status = pkg.getStatus();
        if (STATUS_READY.equals(status) && StringUtils.hasText(pkg.getObjectKey())) {
            return pkg;
        }
        if (STATUS_FAILED.equals(status)) {
            String err = pkg.getErrorMessage();
            throw new BusinessException(409,
                    StringUtils.hasText(err) ? ("ZIP 生成失败：" + err) : "ZIP 生成失败，请在运维中重建");
        }
        if (STATUS_PENDING.equals(status) || STATUS_RUNNING.equals(status)) {
            throw new BusinessException(409, "ZIP 正在生成中，请稍后重试");
        }
        throw new BusinessException(404, "ZIP 尚未生成，请稍后重试");
    }

    @Override
    public void deleteByTaskId(Long prescriptionTaskId) {
        if (prescriptionTaskId == null) {
            return;
        }
        BusiPrescriptionTask busi = busiPrescriptionTaskMapper.selectById(prescriptionTaskId);
        if (busi == null) {
            return;
        }
        TbPrescriptionArtifactPackage pkg = findZip(prescriptionTaskId);
        if (pkg != null && StringUtils.hasText(pkg.getObjectKey())) {
            try {
                rustFsObjectService.delete(pkg.getObjectKey()).join();
            } catch (Exception e) {
                log.warn("operation=ZIP_OBJECT_DELETE outcome=FAILED taskId={} errorClass={}",
                        prescriptionTaskId, e.getClass().getSimpleName());
            }
        }
        busi.setZipPackage("{}");
        busi.setUpdateTime(new Date());
        busiPrescriptionTaskMapper.updateById(busi);
    }

    /**
     * type=zip：优先 key {@code zip}；若无则取首个 status=ready 的条目。
     * 其它 type：按 artifactType 同名 key。
     */
    @SuppressWarnings("unchecked")
    private Map<String, Object> resolveArtifactNode(Map<String, Object> root, String artifactType) {
        Object direct = root.get(artifactType);
        if (direct instanceof Map<?, ?> map) {
            return (Map<String, Object>) map;
        }
        if (ARTIFACT_TYPE_ZIP.equals(artifactType)) {
            for (Map.Entry<String, Object> e : root.entrySet()) {
                if (!(e.getValue() instanceof Map<?, ?> map)) {
                    continue;
                }
                Map<String, Object> node = (Map<String, Object>) map;
                if (STATUS_READY.equals(asString(node.get("status")))) {
                    return node;
                }
            }
        }
        return null;
    }

    private TbPrescriptionArtifactPackage toDto(Long taskId, String artifactType, Map<String, Object> node) {
        TbPrescriptionArtifactPackage pkg = new TbPrescriptionArtifactPackage();
        pkg.setPrescriptionTaskId(taskId);
        pkg.setArtifactType(artifactType);
        pkg.setStatus(asString(node.get("status")));
        pkg.setBucket(asString(node.get("bucket")));
        pkg.setObjectKey(firstNonBlank(asString(node.get("objectKey")), asString(node.get("object_key"))));
        pkg.setSizeBytes(asLong(node.get("sizeBytes"), node.get("size_bytes")));
        pkg.setEtag(asString(node.get("etag")));
        pkg.setContentType(firstNonBlank(asString(node.get("contentType")), asString(node.get("content_type"))));
        pkg.setJobId(firstNonBlank(asString(node.get("jobId")), asString(node.get("job_id"))));
        pkg.setErrorMessage(firstNonBlank(asString(node.get("errorMessage")), asString(node.get("error_message"))));
        pkg.setAlgorithmRunId(asLong(node.get("algorithmRunId"), node.get("algorithm_run_id")));
        pkg.setReadyTime(asDate(node.get("readyTime"), node.get("ready_time")));
        return pkg;
    }

    private Map<String, Object> parseZipPackage(String raw) {
        if (!StringUtils.hasText(raw) || "{}".equals(raw.trim())) {
            return new LinkedHashMap<>();
        }
        try {
            Map<String, Object> map = objectMapper.readValue(raw, new TypeReference<>() {
            });
            return map == null ? new LinkedHashMap<>() : new LinkedHashMap<>(map);
        } catch (Exception e) {
            return new LinkedHashMap<>();
        }
    }

    private static String asString(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    private static String firstNonBlank(String a, String b) {
        if (StringUtils.hasText(a)) {
            return a;
        }
        return StringUtils.hasText(b) ? b : null;
    }

    private static Long asLong(Object primary, Object fallback) {
        Long v = toLong(primary);
        return v != null ? v : toLong(fallback);
    }

    private static Long toLong(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number n) {
            return n.longValue();
        }
        try {
            return Long.parseLong(String.valueOf(value).trim());
        } catch (Exception e) {
            return null;
        }
    }

    private static Date asDate(Object primary, Object fallback) {
        Date v = toDate(primary);
        return v != null ? v : toDate(fallback);
    }

    private static Date toDate(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Date d) {
            return d;
        }
        if (value instanceof Number n) {
            return new Date(n.longValue());
        }
        String text = String.valueOf(value).trim();
        if (!StringUtils.hasText(text)) {
            return null;
        }
        try {
            return Date.from(java.time.Instant.parse(text));
        } catch (Exception ignored) {
        }
        try {
            return new Date(Long.parseLong(text));
        } catch (Exception e) {
            return null;
        }
    }
}
