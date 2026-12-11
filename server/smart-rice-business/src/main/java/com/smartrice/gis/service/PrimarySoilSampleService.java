package com.smartrice.gis.service;

import com.smartrice.gis.mapper.SoilFieldMapper;
import com.smartrice.gis.models.vo.*;
import jakarta.annotation.Resource;
import org.springframework.stereotype.Service;
import java.util.*;

/** Independent binding evidence. Never fabricates an execution-ready dataset. */
@Service
public class PrimarySoilSampleService {
    @Resource private SoilFieldMapper mapper;
    @Resource private FarmScopeService authorization;

    public SoilNutrientVO find(Long fieldId) {
        authorization.requireFieldAccess(null, fieldId);
        return mapper.selectNutrientListByFieldId(fieldId).stream()
                .filter(n -> Boolean.TRUE.equals(n.getPrimarySample())).findFirst().orElse(null);
    }

    public CultivationSoilEligibilityVO executionReadiness(Long fieldId, SoilNutrientVO sample) {
        Map<String,Double> values = new LinkedHashMap<>();
        values.put("organic_matter_g_per_kg", number(sample.getOrganicMatterGKg()));
        values.put("total_n_g_per_kg", number(sample.getTotalNGKg()));
        values.put("total_p_mg_per_kg", sample.getTotalPGKg()==null?null:sample.getTotalPGKg().doubleValue()*1000);
        values.put("total_k_mg_per_kg", sample.getTotalKGKg()==null?null:sample.getTotalKGKg().doubleValue()*1000);
        values.put("ph", number(sample.getPh()));
        // Current source schema has no measured moisture. Primary coverage does
        // not make this value known and does not authorize defaults/interpolation.
        values.put("moisture_g_per_kg", null);
        Map<String,SoilVariableEligibilityVO> variables = new LinkedHashMap<>();
        List<String> missing = new ArrayList<>();
        List<String> measured = new ArrayList<>();
        Map<String,Object> provenance = new LinkedHashMap<>();
        provenance.put("fieldId",fieldId.toString());
        provenance.put("samplePointId",sample.getId().toString());
        provenance.put("assignmentType",sample.getAssignmentType());
        provenance.put("assignmentPolicy",sample.getAssignmentPolicy());
        provenance.put("originalContainingFieldId",sample.getOriginalContainingFieldId());
        provenance.put("sourceSha256",sample.getSourceSha256());
        provenance.put("sourceReference",sample.getSourceReference());
        provenance.put("sourceRow",sample.getSourceRow());
        for (var entry : values.entrySet()) {
            boolean valid = entry.getValue()!=null && Double.isFinite(entry.getValue()) && entry.getValue()>=0;
            // Canonical moisture is optional validation metadata, never an
            // execution prerequisite. Keep unknown moisture null, not estimated.
            boolean optional = "moisture_g_per_kg".equals(entry.getKey());
            if (!valid && !optional) missing.add(entry.getKey());
            else if (valid && "IN_FIELD_MEASURED".equals(sample.getAssignmentType())) measured.add(entry.getKey());
            String unit = entry.getKey().equals("ph")?"pH":entry.getKey().contains("mg_per")?"mg/kg":"g/kg";
            variables.put(entry.getKey(),new SoilVariableEligibilityVO(entry.getKey(),unit,
                    valid?sample.getAssignmentType():optional?"OPTIONAL_MISSING":"BLOCKED",valid?entry.getValue():null,
                    sample.getId(),null,provenance,List.of(sample.getId()),1,
                    sample.getAssignmentDistanceM(),sample.getAssignmentDistanceM(),sample.getSourceSha256(),
                    valid || optional?null:"MISSING_MEASURED_INPUT"));
        }
        String status = missing.isEmpty() ? "READY_PRIMARY_SAMPLE" : "BLOCKED_MISSING_MEASURED_INPUTS";
        return new CultivationSoilEligibilityVO(fieldId,status,
                measured,List.of(),missing,missing,variables);
    }

    private Double number(java.math.BigDecimal value) { return value==null?null:value.doubleValue(); }
}
