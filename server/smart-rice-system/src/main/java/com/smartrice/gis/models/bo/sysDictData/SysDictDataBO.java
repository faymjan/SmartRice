package com.smartrice.gis.models.bo.sysDictData;

import com.smartrice.gis.common.validation.CreateGroup;
import com.smartrice.gis.common.validation.UpdateGroup;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class SysDictDataBO implements Serializable {
    @NotNull(message = "dict code is required", groups = UpdateGroup.class)
    private Long dictCode;

    @Min(value = 0, message = "dictSort must be >= 0", groups = {CreateGroup.class, UpdateGroup.class})
    @Max(value = 2147483647, message = "dictSort too large", groups = {CreateGroup.class, UpdateGroup.class})
    private Integer dictSort;

    /**
     * SQL: DICT_LABEL DEFAULT '' 且业务上要求必填
     */
    @NotBlank(message = "dict label is required", groups = {CreateGroup.class, UpdateGroup.class})
    private String dictLabel;

    /**
     * SQL: DICT_VALUE DEFAULT '' 且业务上要求必填
     */
    @NotBlank(message = "dict value is required", groups = {CreateGroup.class, UpdateGroup.class})
    private String dictValue;

    /**
     * SQL: DICT_TYPE DEFAULT '' 且业务上要求必填
     */
    @NotBlank(message = "dict type is required", groups = {CreateGroup.class, UpdateGroup.class})
    private String dictType;

    private String cssClass;
    private String listClass;

    /**
     * SQL: IS_DEFAULT 仅允许 Y/N，默认 N
     * - create 时要求传入（否则会触发 NotBlank）
     * - update 时允许不传（不参与校验）
     */
    @NotBlank(message = "isDefault is required", groups = CreateGroup.class)
    @Pattern(regexp = "^[YN]$", message = "isDefault must be Y or N", groups = {CreateGroup.class, UpdateGroup.class})
    private String isDefault;

    /**
     * 状态：1-正常，0-禁用
     */
    @NotBlank(message = "status is required", groups = CreateGroup.class)
    @Pattern(regexp = "^[01]$", message = "status must be 0 or 1", groups = {CreateGroup.class, UpdateGroup.class})
    private String status;

    private String remark;
}
