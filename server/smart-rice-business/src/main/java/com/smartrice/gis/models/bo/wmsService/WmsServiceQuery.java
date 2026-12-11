package com.smartrice.gis.models.bo.wmsService;

import com.smartrice.gis.common.request.BasePageQuery;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@EqualsAndHashCode(callSuper = true)
@Data
@NoArgsConstructor
@AllArgsConstructor
public class WmsServiceQuery extends BasePageQuery implements Serializable {
    private Long parentId;
    private Integer nodeType;
    private String name;
    private Integer status;
}
