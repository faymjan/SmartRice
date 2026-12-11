package com.smartrice.gis.service;

import com.smartrice.gis.models.domain.busi.BusiPrescriptionTaskFile;

import java.util.List;

public interface RasterScopeService {
    BusiPrescriptionTaskFile inspectAndClassify(Long taskId, Long fileId);
    List<BusiPrescriptionTaskFile> clipTaskInputs(Long taskId, boolean confirmed);
}
