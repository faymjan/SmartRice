package com.smartrice.gis.models.bo.busi;

import com.smartrice.gis.common.request.BasePageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

@Data
@EqualsAndHashCode(callSuper = true)
public class BusiPrescriptionTaskQuery extends BasePageQuery {
    private Long farmId;
    private String taskName;
    private String status;
    private String algorithmMode;
    private Boolean includeTestOnly;
}
