package com.smartrice.gis.models.bo.sysConfig;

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
public class SysConfigQuery extends BasePageQuery implements Serializable {
    private String configName;
    private String configKey;
    private String configType;
}
