package com.smartrice.gis.web.business;

import cn.dev33.satoken.annotation.SaCheckLogin;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.models.bo.soilField.SoilFieldQuery;
import com.smartrice.gis.models.vo.FieldMetricHistoryPointVO;
import com.smartrice.gis.models.vo.FieldStatisticVO;
import com.smartrice.gis.models.vo.ScreenFieldDetailVO;
import com.smartrice.gis.models.vo.ScreenGrowthPhenologyVO;
import com.smartrice.gis.models.vo.ScreenSoilFieldVO;
import com.smartrice.gis.models.vo.SoilFieldFarmingRecordVO;
import com.smartrice.gis.service.GrowthStageTemplateService;
import com.smartrice.gis.service.ScreenService;
import jakarta.annotation.Resource;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 大屏统计接口
 */
@RestController
@RequestMapping("/business/screen")
public class ScreenController {
    @Resource
    private ScreenService screenService;

    @Resource
    private GrowthStageTemplateService growthStageTemplateService;


    /**
     * 田块信息统计接口
     */
    @RequestMapping("/field-statistic")
    public Result<FieldStatisticVO> field() {
        FieldStatisticVO fieldStatisticVO = screenService.queryFieldStatisticData();
        return Result.success(fieldStatisticVO);
    }

    /**
     * 全量田块列表,带面积计算
     */
    @RequestMapping("/field-list")
    public Result<List<ScreenSoilFieldVO>> fieldList(SoilFieldQuery query) {
        List<ScreenSoilFieldVO> soilFieldVOList = screenService.queryFieldList(query);
        return Result.success(soilFieldVOList);
    }

    /**
     * 当前活动农场范围内的田块详情。
     */
    @GetMapping("/field-detail/{id}")
    public Result<ScreenFieldDetailVO> fieldDetail(@PathVariable Long id,
                                                 @RequestParam(value = "withNutrient", defaultValue = "true") Boolean withNutrient,
                                                 @RequestParam(value = "withGeom", defaultValue = "false") Boolean withGeom) {
        return Result.success(screenService.queryFieldDetail(id, withNutrient, withGeom));
    }

    /**
     * 当前活动农场范围内的田块指标历史。
     */
    @GetMapping("/field-detail/{id}/history")
    public Result<List<FieldMetricHistoryPointVO>> fieldHistory(@PathVariable Long id,
                                                                @RequestParam("metric") String metric,
                                                                @RequestParam(value = "from", required = false) String from,
                                                                @RequestParam(value = "to", required = false) String to) {
        return Result.success(screenService.queryFieldMetricHistory(id, metric, from, to));
    }

    /**
     * 登录用户查看田块农事记录；管理端写接口仍保持 ADMIN_ONLY。
     */
    @SaCheckLogin
    @GetMapping("/field-detail/{id}/operations")
    public Result<List<SoilFieldFarmingRecordVO>> fieldOperations(@PathVariable Long id) {
        return Result.success(screenService.queryFieldOperations(id));
    }

    /**
     * 沙盘【水稻生育期】面板：读取默认启用的生育期模板
     */
    @GetMapping("/growth-phenology")
    public Result<ScreenGrowthPhenologyVO> growthPhenology(
            @RequestParam(value = "cropType", required = false, defaultValue = "1") String cropType) {
        return Result.success(growthStageTemplateService.queryScreenPhenology(cropType));
    }

}
