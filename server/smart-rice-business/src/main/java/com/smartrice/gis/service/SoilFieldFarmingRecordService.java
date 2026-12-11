package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.models.bo.soilFieldFarmingRecord.SoilFieldFarmingRecordBO;
import com.smartrice.gis.models.domain.TbSoilFieldFarmingRecord;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;

import java.util.List;

public interface SoilFieldFarmingRecordService extends IService<TbSoilFieldFarmingRecord> {
    void createRecord(SoilFieldFarmingRecordBO bo);

    void updateRecord(SoilFieldFarmingRecordBO bo);

    SoilFieldFarmingRecordVO getVoById(Long id);

    List<SoilFieldFarmingRecordVO> listByFieldId(Long fieldId);
}
