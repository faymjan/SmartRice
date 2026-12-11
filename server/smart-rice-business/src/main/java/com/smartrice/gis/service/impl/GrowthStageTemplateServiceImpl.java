package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.bean.copier.CopyOptions;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.GrowthStageTemplateMapper;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateBO;
import com.smartrice.gis.models.bo.growthStageTemplate.GrowthStageTemplateQuery;
import com.smartrice.gis.models.domain.TbGrowthStageTemplate;
import com.smartrice.gis.models.vo.GrowthStageTemplateItemVO;
import com.smartrice.gis.models.vo.GrowthStageTemplateVO;
import com.smartrice.gis.models.vo.ScreenGrowthPhenologyVO;
import com.smartrice.gis.service.GrowthStageTemplateService;
import jakarta.annotation.Resource;
import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;

@Service
public class GrowthStageTemplateServiceImpl extends ServiceImpl<GrowthStageTemplateMapper, TbGrowthStageTemplate>
        implements GrowthStageTemplateService {

    @Resource
    private ObjectMapper objectMapper;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createTemplate(GrowthStageTemplateBO bo) {
        assertTemplateKeyUnique(bo.getTemplateKey(), null);
        TbGrowthStageTemplate entity = new TbGrowthStageTemplate();
        BeanUtils.copyProperties(bo, entity);
        applyDefaults(entity);
        validateStagesJson(entity.getStages());
        validateCurrentStageCode(entity.getCurrentStageCode(), entity.getStages());
        if (entity.getIsDefault() != null && entity.getIsDefault() == 1) {
            clearOtherDefault(entity.getCropType(), null);
        }
        entity.setCreateTime(new Date());
        entity.setUpdateTime(new Date());
        this.save(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateTemplate(GrowthStageTemplateBO bo) {
        TbGrowthStageTemplate entity = this.getById(bo.getId());
        if (entity == null) {
            throw new BusinessException(404, "生育期模板不存在");
        }
        if (StringUtils.hasText(bo.getTemplateKey()) && !bo.getTemplateKey().equals(entity.getTemplateKey())) {
            assertTemplateKeyUnique(bo.getTemplateKey(), entity.getId());
        }
        BeanUtil.copyProperties(bo, entity, CopyOptions.create().setIgnoreNullValue(true));
        applyDefaults(entity);
        validateStagesJson(entity.getStages());
        validateCurrentStageCode(entity.getCurrentStageCode(), entity.getStages());
        if (entity.getIsDefault() != null && entity.getIsDefault() == 1) {
            clearOtherDefault(entity.getCropType(), entity.getId());
        }
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public GrowthStageTemplateVO getVoById(Long id) {
        TbGrowthStageTemplate entity = this.getById(id);
        return entity == null ? null : toVo(entity);
    }

    @Override
    public List<GrowthStageTemplateVO> listAll(GrowthStageTemplateQuery query) {
        LambdaQueryWrapper<TbGrowthStageTemplate> wrapper = new LambdaQueryWrapper<>();
        if (query != null) {
            if (StringUtils.hasText(query.getTemplateKey())) {
                wrapper.like(TbGrowthStageTemplate::getTemplateKey, query.getTemplateKey().trim());
            }
            if (StringUtils.hasText(query.getTemplateName())) {
                wrapper.like(TbGrowthStageTemplate::getTemplateName, query.getTemplateName().trim());
            }
            if (StringUtils.hasText(query.getCropType())) {
                wrapper.eq(TbGrowthStageTemplate::getCropType, query.getCropType().trim());
            }
            if (query.getIsEnabled() != null) {
                wrapper.eq(TbGrowthStageTemplate::getIsEnabled, query.getIsEnabled());
            }
        }
        wrapper.orderByDesc(TbGrowthStageTemplate::getIsDefault)
                .orderByDesc(TbGrowthStageTemplate::getUpdateTime);
        return this.list(wrapper).stream().map(this::toVo).collect(Collectors.toList());
    }

    @Override
    public ScreenGrowthPhenologyVO queryScreenPhenology(String cropType) {
        String resolvedCropType = StringUtils.hasText(cropType) ? cropType.trim() : "1";
        TbGrowthStageTemplate entity = this.baseMapper.selectDefaultEnabled(resolvedCropType);
        if (entity == null) {
            entity = this.baseMapper.selectDefaultEnabled(null);
        }
        if (entity == null) {
            throw new BusinessException(404, "未配置启用的生育期模板");
        }
        ScreenGrowthPhenologyVO vo = new ScreenGrowthPhenologyVO();
        vo.setTemplateId(entity.getId());
        vo.setTemplateKey(entity.getTemplateKey());
        vo.setTemplateName(entity.getTemplateName());
        vo.setCropType(entity.getCropType());
        // 静态 current_stage_code 优先；为空时按当天日期在物候窗口内动态推断
        String currentStageCode = entity.getCurrentStageCode();
        if (!StringUtils.hasText(currentStageCode)) {
            currentStageCode = inferCurrentStageCodeByDate(entity.getStages());
        }
        vo.setCurrentStageCode(currentStageCode);
        vo.setStages(parseStages(entity.getStages()));
        return vo;
    }

    /**
     * 按当天日期（MM-dd）在生育期阶段的 windowStart/windowEnd 窗口内推断当前阶段。
     * 茬口外（无窗口命中）向最近边界阶段收敛；解析失败返回 null（由调用方决定兜底）。
     */
    private String inferCurrentStageCodeByDate(String stagesJson) {
        if (!StringUtils.hasText(stagesJson)) {
            return null;
        }
        try {
            JsonNode stages = objectMapper.readTree(stagesJson);
            if (stages == null || !stages.isArray()) {
                return null;
            }
            String mmdd = LocalDate.now().format(DateTimeFormatter.ofPattern("MM-dd"));
            String firstCode = null;
            String firstStart = null;
            String lastCode = null;
            String lastEnd = null;
            for (JsonNode node : stages) {
                if (node == null || node.isNull()) {
                    continue;
                }
                String start = node.path("windowStart").asText(null);
                String end = node.path("windowEnd").asText(null);
                String code = node.path("code").asText(null);
                if (start == null || end == null || code == null || start.isEmpty() || end.isEmpty()) {
                    continue;
                }
                if (firstCode == null) {
                    firstCode = code;
                    firstStart = start;
                }
                lastCode = code;
                lastEnd = end;
                if (end.compareTo(start) >= 0) {
                    if (mmdd.compareTo(start) >= 0 && mmdd.compareTo(end) <= 0) {
                        return code;
                    }
                } else {
                    // 跨年窗口（如 11-05 ~ 次年 04-20）
                    if (mmdd.compareTo(start) >= 0 || mmdd.compareTo(end) <= 0) {
                        return code;
                    }
                }
            }
            // 茬口外：向最近边界阶段收敛
            if (firstStart != null && mmdd.compareTo(firstStart) < 0) {
                return firstCode;
            }
            if (lastEnd != null) {
                return lastCode;
            }
            return null;
        } catch (Exception ignored) {
            return null;
        }
    }

    private void assertTemplateKeyUnique(String templateKey, Long excludeId) {
        if (!StringUtils.hasText(templateKey)) {
            return;
        }
        LambdaQueryWrapper<TbGrowthStageTemplate> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(TbGrowthStageTemplate::getTemplateKey, templateKey.trim());
        if (excludeId != null) {
            wrapper.ne(TbGrowthStageTemplate::getId, excludeId);
        }
        if (this.count(wrapper) > 0) {
            throw new BusinessException(400, "模板键已存在：" + templateKey.trim());
        }
    }

    private void applyDefaults(TbGrowthStageTemplate entity) {
        if (!StringUtils.hasText(entity.getCropType())) {
            entity.setCropType("1");
        }
        if (entity.getIsDefault() == null) {
            entity.setIsDefault(0);
        }
        if (entity.getIsEnabled() == null) {
            entity.setIsEnabled(1);
        }
        if (!StringUtils.hasText(entity.getStages())) {
            entity.setStages("[]");
        }
    }

    private void validateStagesJson(String stagesJson) {
        List<GrowthStageTemplateItemVO> stages = parseStages(stagesJson);
        for (GrowthStageTemplateItemVO stage : stages) {
            if (stage == null || !StringUtils.hasText(stage.getCode()) || !StringUtils.hasText(stage.getLabel())) {
                throw new BusinessException(400, "阶段项 code 与 label 不能为空");
            }
        }
    }

    private void validateCurrentStageCode(String currentStageCode, String stagesJson) {
        if (!StringUtils.hasText(currentStageCode)) {
            return;
        }
        List<GrowthStageTemplateItemVO> stages = parseStages(stagesJson);
        boolean matched = stages.stream()
                .anyMatch(item -> item != null && currentStageCode.equals(item.getCode()));
        if (!matched) {
            throw new BusinessException(400, "当前阶段 code 不在阶段列表中");
        }
    }

    private void clearOtherDefault(String cropType, Long excludeId) {
        LambdaUpdateWrapper<TbGrowthStageTemplate> wrapper = new LambdaUpdateWrapper<>();
        wrapper.eq(TbGrowthStageTemplate::getCropType, StringUtils.hasText(cropType) ? cropType : "1")
                .eq(TbGrowthStageTemplate::getIsDefault, 1)
                .set(TbGrowthStageTemplate::getIsDefault, 0);
        if (excludeId != null) {
            wrapper.ne(TbGrowthStageTemplate::getId, excludeId);
        }
        this.update(wrapper);
    }

    private List<GrowthStageTemplateItemVO> parseStages(String json) {
        if (!StringUtils.hasText(json)) {
            return Collections.emptyList();
        }
        try {
            List<GrowthStageTemplateItemVO> stages = objectMapper.readValue(json,
                    new TypeReference<List<GrowthStageTemplateItemVO>>() {
                    });
            if (stages == null) {
                return Collections.emptyList();
            }
            stages.sort(Comparator.comparing(
                    item -> item.getSortOrder() == null ? Integer.MAX_VALUE : item.getSortOrder()));
            return stages;
        } catch (Exception ex) {
            throw new BusinessException(400, "阶段 JSON 格式无效");
        }
    }

    private GrowthStageTemplateVO toVo(TbGrowthStageTemplate entity) {
        GrowthStageTemplateVO vo = new GrowthStageTemplateVO();
        BeanUtils.copyProperties(entity, vo, "stages");
        vo.setStages(parseStages(entity.getStages()));
        return vo;
    }
}
