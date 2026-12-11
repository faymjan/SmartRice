package com.smartrice.gis.models.bo.soilNutrient;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.math.BigDecimal;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SoilNutrientBO implements Serializable {
    @NotNull(message = "主键ID不能为空", groups = UpdateGroup.class)
    private Long id;

    private Long rawNo;

    @Size(max = 32, message = "行政区划加编号长度不能超过32", groups = {CreateGroup.class, UpdateGroup.class})
    private String adminCodeNo;

    private BigDecimal longitude;
    private BigDecimal latitude;
    private BigDecimal ph;
    private BigDecimal organicMatterGKg;
    private BigDecimal alkaliNMgKg;
    private BigDecimal availableKMgKg;
    private BigDecimal availablePMgKg;
    private BigDecimal totalNGKg;
    private BigDecimal totalKGKg;
    private BigDecimal totalPGKg;
    private Integer tx;
    private Integer ty;
    /** Required for every newly created usable sampling point. */
    private Long fieldId;
    /** Optional explicit existing batch.  Normal entry leaves this empty and creates a batch. */
    private Long samplingDatasetId;
    private String sourceType;
    private String sourceReference;
    private java.time.LocalDate samplingDate;
    private Long createBy;
    private Long updateBy;

    @Size(max = 512, message = "备注长度不能超过512", groups = {CreateGroup.class, UpdateGroup.class})
    private String remark;
}
