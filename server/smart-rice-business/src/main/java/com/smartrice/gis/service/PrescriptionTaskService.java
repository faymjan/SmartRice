package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.models.bo.plantingPlan.BboxFieldQuery;
import com.smartrice.gis.models.bo.prescription.PrescriptionTaskBO;
import com.smartrice.gis.models.bo.prescription.PrescriptionTaskQuery;
import com.smartrice.gis.models.domain.TbPrescriptionTask;
import com.smartrice.gis.models.vo.PrescriptionTaskVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;

import java.util.List;
import java.util.Map;

public interface PrescriptionTaskService extends IService<TbPrescriptionTask>, IBaseService<TbPrescriptionTask, PrescriptionTaskVO> {

    Long createPrescriptionTask(PrescriptionTaskBO bo);

    void updatePrescriptionTask(PrescriptionTaskBO bo);

    void deletePrescriptionTask(Long id);

    PrescriptionTaskVO getDetailById(Long id);

    PageResult<PrescriptionTaskVO> listByPage(PrescriptionTaskQuery query);

    List<ScreenSoilFieldVO> queryFieldsByBbox(BboxFieldQuery query);

    Map<String, Object> buildAoiFromFields(List<Long> fieldIds);
}
