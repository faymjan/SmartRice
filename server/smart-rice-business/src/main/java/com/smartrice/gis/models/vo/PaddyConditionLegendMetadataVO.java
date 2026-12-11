package com.smartrice.gis.models.vo;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
public class PaddyConditionLegendMetadataVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Boolean available;
    private String format;
    private String styleName;
    @JsonProperty("legend_title")
    private String legendTitle;
    @JsonProperty("legend_unit")
    private String legendUnit;
    @JsonProperty("legend_classes")
    private JsonNode legendClasses;
    @JsonProperty("break_provenance")
    private String breakProvenance;
    @JsonProperty("semantic_key")
    private String semanticKey;
    private Integer year;
    @JsonProperty("applicable_years")
    private JsonNode applicableYears;
    @JsonProperty("classification_type")
    private String classificationType;
    private JsonNode breaks;
    private JsonNode labels;
    private JsonNode colors;
    @JsonProperty("nodata_color")
    private String nodataColor;
    @JsonProperty("nodata_label")
    private String nodataLabel;
    @JsonProperty("nodata_rendering")
    private String nodataRendering;
    private String source;
    @JsonProperty("source_version")
    private String sourceVersion;

    public PaddyConditionLegendMetadataVO(Boolean available, String format, String styleName) {
        this.available = available;
        this.format = format;
        this.styleName = styleName;
    }
}
