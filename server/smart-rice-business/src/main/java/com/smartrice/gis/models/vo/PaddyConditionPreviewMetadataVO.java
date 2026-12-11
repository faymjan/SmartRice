package com.smartrice.gis.models.vo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PaddyConditionPreviewMetadataVO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Integer sourceYear;
    private String filename;
    private String url;
    private String mediaType;
    private String checksumSha256;
    private String sourceType;
    private String sourceReference;
    private String displayFilename;
    private String displayUrl;
    private String displayChecksumSha256;
    private PaddyConditionPreviewDisplayMetadataVO display;
    private String assetId;
    private String version;
    private String contentHash;
    private String displayPreviewUrl;
    private String originalAssetUrl;
    private Integer width;
    private Integer height;
    private Long bytes;
    private String mimeType;
}
