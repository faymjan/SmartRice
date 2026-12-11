package com.smartrice.gis.service.busi;

import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskCreateBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskFileBO;
import com.smartrice.gis.models.bo.busi.BusiPrescriptionTaskQuery;
import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;

public interface BusiPrescriptionTaskService {
    Long create(BusiPrescriptionTaskCreateBO bo);

    void update(Long id, BusiPrescriptionTaskCreateBO bo);

    void delete(Long id);

    BusiPrescriptionTaskVO getById(Long id);

    PageResult<BusiPrescriptionTaskVO> page(BusiPrescriptionTaskQuery query);

    Long addFile(Long taskId, BusiPrescriptionTaskFileBO bo);

    void removeFile(Long taskId, Long fileId);
}
