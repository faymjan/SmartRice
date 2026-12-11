package com.smartrice.gis.models.bo.sysDictType;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysDictTypeBO implements Serializable {
    @NotNull(message = "???ID??????", groups = UpdateGroup.class)
    private Long dictId;

    @NotBlank(message = "????????????", groups = {CreateGroup.class, UpdateGroup.class})
    private String dictName;

    @NotBlank(message = "????????????", groups = {CreateGroup.class, UpdateGroup.class})
    private String dictType;

    private String remark;
}
