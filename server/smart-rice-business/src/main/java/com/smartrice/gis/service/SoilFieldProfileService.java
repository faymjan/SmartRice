package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.models.bo.soilFieldProfile.SoilFieldProfileBO;
import com.smartrice.gis.models.domain.TbSoilFieldProfile;
import com.smartrice.gis.models.vo.SoilFieldProfileVO;

import java.util.List;

public interface SoilFieldProfileService extends IService<TbSoilFieldProfile> {
    void createProfile(SoilFieldProfileBO bo);

    void updateProfile(SoilFieldProfileBO bo);

    SoilFieldProfileVO getVoById(Long id);

    List<SoilFieldProfileVO> listByFieldId(Long fieldId);
}
