package com.smartrice.gis.models.enums.busi;

import lombok.Getter;

/** busi_map_publish.layer_kind */
@Getter
public enum BusiLayerKindEnum {
    PRESCRIPTION_MAP("prescription_map", "主处方图"),
    PRESCRIPTION_LEVEL("prescription_level", "分级图"),
    NITROGEN_REQUIREMENT("nitrogen_requirement", "需氮量"),
    THEMATIC_AGB("thematic_agb", "AGB专题"),
    THEMATIC_PNC("thematic_pnc", "PNC专题"),
    THEMATIC_NNI("thematic_nni", "NNI专题"),
    THEMATIC_CLUSTER("thematic_cluster", "聚类专题");

    private final String code;
    private final String label;

    BusiLayerKindEnum(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public static BusiLayerKindEnum fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (BusiLayerKindEnum value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        return null;
    }

    public static BusiLayerKindEnum require(String code) {
        BusiLayerKindEnum value = fromCode(code);
        if (value == null) {
            throw new IllegalArgumentException("invalid layer kind: " + code);
        }
        return value;
    }
}
