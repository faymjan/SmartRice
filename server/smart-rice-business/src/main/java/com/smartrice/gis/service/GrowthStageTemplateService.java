package com.smartrice.gis.service;

import com.baomidou.mybatisplus.extension.service.IService;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateBO;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateQuery;
import com.smartrice.gis.models.domain.TbGrowthStageTemplate;
import com.smartrice.gis.models.vo.GrowthStageTemplateVO;
import com.smartrice.gis.models.vo.ScreenGrowthPhenologyVO;

import java.util.List;

public interface GrowthStageTemplateService extends IService<TbGrowthStageTemplate> {
    void createTemplate(GrowthStageTemplateBO bo);

    void updateTemplate(GrowthStageTemplateBO bo);

    GrowthStageTemplateVO getVoById(Long id);

    List<GrowthStageTemplateVO> listAll(GrowthStageTemplateQuery query);

    ScreenGrowthPhenologyVO queryScreenPhenology(String cropType);
}
