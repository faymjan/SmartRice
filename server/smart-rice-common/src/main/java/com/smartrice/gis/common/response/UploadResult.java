package com.smartrice.gis.common.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * 文件上传结果
 */
@Data
@AllArgsConstructor
@NoArgsConstructor
@Builder
public class UploadResult implements Serializable {
    private static final long serialVersionUID = -8121764226477842810L;

    //oss对象名称
    private String name;
    //oss对象类型
    private String type;
    //oss对象etag
    private String etag;

    /**
     * 静态构造方法
     */
    public static UploadResult build(String name, String type, String etag) {
        return new UploadResult(name, type, etag);
    }
}
