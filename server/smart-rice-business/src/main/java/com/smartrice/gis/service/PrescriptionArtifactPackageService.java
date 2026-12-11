package com.smartrice.gis.service;

import com.smartrice.gis.models.domain.TbPrescriptionArtifactPackage;

/**
 * 处方产物包（ZIP 等）：表由算法侧写入，业务侧只读 + 运维重建触发。
 */
public interface PrescriptionArtifactPackageService {

    String ARTIFACT_TYPE_ZIP = "zip";
    String STATUS_PENDING = "pending";
    String STATUS_RUNNING = "running";
    String STATUS_READY = "ready";
    String STATUS_FAILED = "failed";

    TbPrescriptionArtifactPackage findByTaskAndType(Long prescriptionTaskId, String artifactType);

    TbPrescriptionArtifactPackage findZip(Long prescriptionTaskId);

    /** ready 时返回记录，否则抛业务异常。 */
    TbPrescriptionArtifactPackage requireReadyZip(Long prescriptionTaskId);

    void deleteByTaskId(Long prescriptionTaskId);
}
