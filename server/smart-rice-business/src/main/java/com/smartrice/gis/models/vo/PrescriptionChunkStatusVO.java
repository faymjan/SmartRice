package com.smartrice.gis.models.vo;

import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PrescriptionChunkStatusVO implements Serializable {

    @JsonSerialize(using = ToStringSerializer.class)
    private Long uploadSessionId;

    @JsonSerialize(using = ToStringSerializer.class)
    private Long taskId;

    private String status;
    private Integer partCount;
    private Integer partSize;
    private Long fileSize;
    private String originalName;
    private String expireAt;
    /** 已上传分片号（1-based） */
    private List<Integer> uploadedChunkNumbers;
}
