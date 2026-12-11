package com.smartrice.gis.models.bo.sysDictData;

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
public class SysDictDataQuery extends BasePageQuery implements Serializable {
    private String dictType;
    private String dictLabel;
    private String status;
}
