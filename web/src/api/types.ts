/**
 * 响应数据对象
 */
export interface ResponseData<T> {
    /**
     * 状态码
     */
    code: number;
    /**
     * 提示消息
     */
    msg?: string;
    /**
     * 数据对象
     */
    data?: T;
    /**
     * 分页列表
     */
    rows?: T[];
    /**
     * 总条数
     */
    totoal?: number;
}

export type ElTagType = 'primary' | 'success' | 'info' | 'warning' | 'danger';

/**
 * 字典数据  数据配置
 */
export interface DictDataOption {
    label: string;
    value: string;
    elTagType?: ElTagType;
    elTagClass?: string;
    /**
     * 兼容后端/字典返回的字段：有些字典会把它当成 el-tag 的 type 来配置。
     * 如 sys_status 中的 "0/1" 可能会携带 listClass: "success"/"danger"/"default" 等。
     */
    listClass?: string;
}

/**
 * 用户角色
 */
export enum UserRole {
    //管理员
    ADMIN = 'ADMIN',
    //普通用户
    COMMON = 'COMMON'
}