package com.smartrice.gis.service.impl;

import cn.hutool.core.bean.BeanUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.impl.ServiceImpl;
import com.smartrice.gis.common.response.PageResult;
import com.smartrice.gis.mapper.SoilNutrientMapper;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientBO;
import com.smartrice.gis.models.bo.soilNutrient.SoilNutrientQuery;
import com.smartrice.gis.models.domain.TbSoilNutrient;
import com.smartrice.gis.models.domain.SamplingDataset;
import com.smartrice.gis.service.SamplingDatasetService;
import com.smartrice.gis.models.vo.SoilNutrientVO;
import com.smartrice.gis.service.SoilNutrientService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.Collections;
import java.util.Date;
import java.util.List;

@Service
public class SoilNutrientServiceImpl extends ServiceImpl<SoilNutrientMapper, TbSoilNutrient> implements SoilNutrientService {
    @org.springframework.beans.factory.annotation.Autowired private SamplingDatasetService samplingDatasetService;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void createSoilNutrient(SoilNutrientBO bo) {
        if (bo == null || bo.getFieldId() == null) {
            throw new com.smartrice.gis.exception.BusinessException(422, "新增采样点必须显式指定 fieldId");
        }
        createSamplingDataset(bo.getFieldId(), List.of(bo));
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long createSamplingDataset(Long fieldId, List<SoilNutrientBO> points) {
        SamplingDataset dataset = samplingDatasetService.createAndFinalize(fieldId, points);
        List<TbSoilNutrient> entities = points.stream().map(point -> {
            if (point == null || point.getLongitude() == null || point.getLatitude() == null) {
                throw new com.smartrice.gis.exception.BusinessException(422, "采样点必须具有有效坐标");
            }
            TbSoilNutrient entity = new TbSoilNutrient();
            org.springframework.beans.BeanUtils.copyProperties(point, entity);
            entity.setFieldId(fieldId);
            entity.setSamplingDatasetId(dataset.getId());
            entity.setBindingStatus("BOUND");
            entity.setCreateTime(new Date()); entity.setUpdateTime(new Date());
            return entity;
        }).toList();
        if (!this.saveBatch(entities)) {
            throw new com.smartrice.gis.exception.BusinessException(500, "采样点写入失败；批次不会生效");
        }
        samplingDatasetService.finalizeActive(dataset);
        return dataset.getId();
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void updateSoilNutrient(SoilNutrientBO bo) {
        if (bo.getFieldId() != null || bo.getSamplingDatasetId() != null) {
            throw new com.smartrice.gis.exception.BusinessException(409, "已绑定采样点不可通过更新接口变更田块或批次");
        }
        TbSoilNutrient entity = new TbSoilNutrient();
        org.springframework.beans.BeanUtils.copyProperties(bo, entity);
        entity.setUpdateTime(new Date());
        this.updateById(entity);
    }

    @Override
    public List<SoilNutrientVO> listAllWithCondition(SoilNutrientQuery query) {
        return getVoList(this.list(buildWrapper(query)));
    }

    @Override
    public PageResult<SoilNutrientVO> listByPage(SoilNutrientQuery query) {
        int pageNum = (query == null || query.getPageNum() == null) ? 1 : query.getPageNum();
        int pageSize = (query == null || query.getPageSize() == null) ? 10 : query.getPageSize();
        Page<TbSoilNutrient> page = new Page<>(pageNum, pageSize);
        Page<TbSoilNutrient> pageInfo = this.page(page, buildWrapper(query));
        return PageResult.success(getVoList(pageInfo.getRecords()), pageInfo.getTotal());
    }

    private LambdaQueryWrapper<TbSoilNutrient> buildWrapper(SoilNutrientQuery query) {
        LambdaQueryWrapper<TbSoilNutrient> wrapper = new LambdaQueryWrapper<>();
        if (query == null) {
            return wrapper;
        }
        wrapper.eq(query.getRawNo() != null, TbSoilNutrient::getRawNo, query.getRawNo());
        wrapper.like(StringUtils.hasText(query.getAdminCodeNo()), TbSoilNutrient::getAdminCodeNo, query.getAdminCodeNo());
        wrapper.ge(query.getMinPh() != null, TbSoilNutrient::getPh, query.getMinPh());
        wrapper.le(query.getMaxPh() != null, TbSoilNutrient::getPh, query.getMaxPh());
        wrapper.orderByAsc(TbSoilNutrient::getRawNo).orderByAsc(TbSoilNutrient::getId);
        return wrapper;
    }

    @Override
    public SoilNutrientVO getVO(TbSoilNutrient source) {
        if (source == null) {
            return null;
        }
        SoilNutrientVO vo = new SoilNutrientVO();
        BeanUtil.copyProperties(source, vo);
        return vo;
    }

    @Override
    public List<SoilNutrientVO> getVoList(List<TbSoilNutrient> sourceList) {
        if (sourceList == null || sourceList.isEmpty()) {
            return Collections.emptyList();
        }
        return sourceList.stream().map(this::getVO).toList();
    }
}
