package com.smartrice.gis.models.vo;

import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionChunkCompleteVO implements Serializable {

    @JsonSerialize(using = ToStringSerializer.class)
    private Long fileId;

    @JsonSerialize(using = ToStringSerializer.class)
    private Long taskId;

    private Long fileSize;
    private String originalName;
    private String uploadedAt;
    private String scopeStatus;
    private String scopeReason;
}
