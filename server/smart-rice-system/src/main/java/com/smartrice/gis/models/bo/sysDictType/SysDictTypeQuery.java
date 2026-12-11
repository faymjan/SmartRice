package com.smartrice.gis.models.bo.sysDictType;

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
public class SysDictTypeQuery extends BasePageQuery implements Serializable {
    private String dictName;
    private String dictType;
}
