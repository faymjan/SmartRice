package com.smartrice.gis.models;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * label-value结构类
 */
@Data
@AllArgsConstructor
@NoArgsConstructor
public class LabelValue<T> implements Serializable {
    private static final long serialVersionUID = -8508203911728529277L;
    //label
    private String label;
    //value
    private T value;
}
