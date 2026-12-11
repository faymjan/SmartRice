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
public class PrescriptionChunkInitVO implements Serializable {

    @JsonSerialize(using = ToStringSerializer.class)
    private Long uploadSessionId;

    @JsonSerialize(using = ToStringSerializer.class)
    private Long taskId;

    private Integer partSize;
    private Integer partCount;
    private Long maxUploadBytes;
    private String expireAt;
    private Long expireInSeconds;
}
