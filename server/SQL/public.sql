-- PostgreSQL 初始化脚本（核心表）
-- 仅含表结构 + COMMENT；主键 ID 由业务侧雪花算法生成，无数据库序列/自增
SET client_encoding = 'UTF8';

-- 字典数据
CREATE TABLE public.sys_dict_data
(
    dict_code   bigint NOT NULL,
    dict_sort   integer      DEFAULT 0,
    dict_label  varchar(100) DEFAULT '',
    dict_value  varchar(100) DEFAULT '',
    dict_type   varchar(100) DEFAULT '',
    css_class   varchar(100) DEFAULT NULL,
    list_class  varchar(100) DEFAULT NULL,
    is_default  char(1)      DEFAULT 'N',
    create_by   bigint,
    create_time timestamp(6),
    update_by   bigint,
    update_time timestamp(6),
    remark      varchar(512) DEFAULT NULL,
    status      varchar(10)  DEFAULT '1',
    CONSTRAINT sys_dict_data_pkey PRIMARY KEY (dict_code)
);

COMMENT ON TABLE public.sys_dict_data IS '字典数据表';
COMMENT ON COLUMN public.sys_dict_data.dict_code IS '字典编码';
COMMENT ON COLUMN public.sys_dict_data.dict_sort IS '字典排序';
COMMENT ON COLUMN public.sys_dict_data.dict_label IS '字典标签';
COMMENT ON COLUMN public.sys_dict_data.dict_value IS '字典键值';
COMMENT ON COLUMN public.sys_dict_data.dict_type IS '字典类型';
COMMENT ON COLUMN public.sys_dict_data.css_class IS '样式属性（其他样式扩展）';
COMMENT ON COLUMN public.sys_dict_data.list_class IS '表格回显样式';
COMMENT ON COLUMN public.sys_dict_data.is_default IS '是否默认（Y是 N否）';
COMMENT ON COLUMN public.sys_dict_data.create_by IS '创建者';
COMMENT ON COLUMN public.sys_dict_data.create_time IS '创建时间';
COMMENT ON COLUMN public.sys_dict_data.update_by IS '更新者';
COMMENT ON COLUMN public.sys_dict_data.update_time IS '更新时间';
COMMENT ON COLUMN public.sys_dict_data.remark IS '备注';
COMMENT ON COLUMN public.sys_dict_data.status IS '状态(1-正常;0-禁用,默认为1)';

-- 字典类型
CREATE TABLE public.sys_dict_type
(
    dict_id     bigint NOT NULL,
    dict_name   varchar(100) DEFAULT '',
    dict_type   varchar(100) DEFAULT '',
    create_time timestamp(6),
    create_by   bigint,
    update_time timestamp(6),
    update_by   bigint,
    remark      varchar(512) DEFAULT NULL,
    CONSTRAINT sys_dict_type_pkey PRIMARY KEY (dict_id)
);

COMMENT ON TABLE public.sys_dict_type IS '字典类型表';
COMMENT ON COLUMN public.sys_dict_type.dict_id IS '字典主键';
COMMENT ON COLUMN public.sys_dict_type.dict_name IS '字典名称';
COMMENT ON COLUMN public.sys_dict_type.dict_type IS '字典类型';
COMMENT ON COLUMN public.sys_dict_type.create_time IS '创建时间';
COMMENT ON COLUMN public.sys_dict_type.create_by IS '创建者';
COMMENT ON COLUMN public.sys_dict_type.update_time IS '更新时间';
COMMENT ON COLUMN public.sys_dict_type.update_by IS '更新者';
COMMENT ON COLUMN public.sys_dict_type.remark IS '备注';

-- 用户（id 由业务雪花算法写入，无序列）
CREATE TABLE public.sys_user
(
    id            bigint                                 NOT NULL,
    user_account  varchar(256)                           NOT NULL,
    user_password varchar(512)                           NOT NULL,
    status        varchar(255) DEFAULT '0'               NOT NULL,
    user_name     varchar(256),
    user_avatar   varchar(1024),
    user_profile  varchar(512),
    user_role     varchar(256) DEFAULT 'user'            NOT NULL,
    create_time   timestamp(6) DEFAULT CURRENT_TIMESTAMP NOT NULL,
    update_time   timestamp(6) DEFAULT CURRENT_TIMESTAMP NOT NULL,
    create_by     varchar(255),
    update_by     varchar(255),
    remark        varchar(512),
    name          varchar(32),
    gender        varchar(128),
    birthday      date,
    email         varchar(360),
    phone_number  varchar(32),
    address       varchar(512),
    CONSTRAINT sys_user_pkey PRIMARY KEY (id)
);

COMMENT ON TABLE public.sys_user IS '用户信息表';
COMMENT ON COLUMN public.sys_user.id IS '主键ID（雪花）';
COMMENT ON COLUMN public.sys_user.user_account IS '账号';
COMMENT ON COLUMN public.sys_user.user_password IS '密码';
COMMENT ON COLUMN public.sys_user.status IS '1正常;0停用';
COMMENT ON COLUMN public.sys_user.user_name IS '用户昵称';
COMMENT ON COLUMN public.sys_user.user_avatar IS '用户头像';
COMMENT ON COLUMN public.sys_user.user_profile IS '用户简介';
COMMENT ON COLUMN public.sys_user.user_role IS '用户角色，ADMIN；COMMON';
COMMENT ON COLUMN public.sys_user.create_time IS '创建时间';
COMMENT ON COLUMN public.sys_user.update_time IS '更新时间';
COMMENT ON COLUMN public.sys_user.create_by IS '创建人';
COMMENT ON COLUMN public.sys_user.update_by IS '更新人';
COMMENT ON COLUMN public.sys_user.remark IS '备注信息';
COMMENT ON COLUMN public.sys_user.name IS '姓名';
COMMENT ON COLUMN public.sys_user.gender IS '性别,数据字典:sys_gender';
COMMENT ON COLUMN public.sys_user.birthday IS '出生年月日';
COMMENT ON COLUMN public.sys_user.email IS '电子邮箱';
COMMENT ON COLUMN public.sys_user.phone_number IS '手机号码';
COMMENT ON COLUMN public.sys_user.address IS '通讯地址';

-- 参数配置
CREATE TABLE public.sys_config
(
    config_id    bigint NOT NULL,
    config_name  varchar(100) DEFAULT '',
    config_key   varchar(100) DEFAULT '',
    config_value varchar(500) DEFAULT '',
    config_type  char(1)      DEFAULT 'N',
    create_by    bigint,
    create_time  timestamp(6),
    update_by    bigint,
    update_time  timestamp(6),
    remark       varchar(500),
    CONSTRAINT sys_config_pkey PRIMARY KEY (config_id)
);

COMMENT ON TABLE public.sys_config IS '参数配置表';
COMMENT ON COLUMN public.sys_config.config_id IS '参数主键（雪花）';
COMMENT ON COLUMN public.sys_config.config_name IS '参数名称';
COMMENT ON COLUMN public.sys_config.config_key IS '参数键名';
COMMENT ON COLUMN public.sys_config.config_value IS '参数键值';
COMMENT ON COLUMN public.sys_config.config_type IS '系统内置（Y是 N否）';
COMMENT ON COLUMN public.sys_config.create_by IS '创建者';
COMMENT ON COLUMN public.sys_config.create_time IS '创建时间';
COMMENT ON COLUMN public.sys_config.update_by IS '更新者';
COMMENT ON COLUMN public.sys_config.update_time IS '更新时间';
COMMENT ON COLUMN public.sys_config.remark IS '备注';


create table tb_soil_field
(
    id          bigint                                      not null
        constraint tb_soil_fields_pkey
            primary key,
    geom        geometry,
    code        varchar(255),
    name        varchar(255),
    create_time timestamp(6),
    update_time timestamp(6),
    remark      varchar(255),
    create_by   varchar(255),
    update_by   varchar(255),
    crop_type   varchar(512) default '1'::character varying not null,
    area        numeric      default 0                      not null
);

comment on table tb_soil_field is '作物地块数据';
comment on column tb_soil_field.id is '主键ID';
comment on column tb_soil_field.geom is '田块范围';
comment on column tb_soil_field.code is '田块编码';
comment on column tb_soil_field.name is '田块名称';
comment on column tb_soil_field.create_time is '创建时间';
comment on column tb_soil_field.update_time is '更新时间';
comment on column tb_soil_field.remark is '备注信息';
comment on column tb_soil_field.create_by is '创建人';
comment on column tb_soil_field.update_by is '更新人';
comment on column tb_soil_field.crop_type is '作物类型,走数据字典:sys_crop_type';
comment on column tb_soil_field.area is '田块面积,单位:平方米';





-- 创建 WMS 服务分组+实例统一表
CREATE TABLE "public"."tb_wms_service"
(
    "id"                     int8 PRIMARY KEY                           NOT NULL,
    "parent_id"              int8                                       NOT NULL DEFAULT 0,           -- 父节点ID：0=顶级分组
    "node_type"              int2                                       NOT NULL,                     -- 节点类型：1-分组 2-服务实例
    "name"                   varchar(128) COLLATE "pg_catalog"."default",                             -- 名称：分组名称/服务名称
    "style_name"             varchar(128) COLLATE "pg_catalog"."default",                             -- 【新增】样式名称（替代原sld_style_id）
    "service_params"         jsonb                                               DEFAULT '{}'::jsonb, -- 服务参数
    "geoserver_workspace"    varchar(128) COLLATE "pg_catalog"."default",                             -- GeoServer工作区
    "geoserver_layer_name"   varchar(128) COLLATE "pg_catalog"."default",                             -- 图层名称
    "geoserver_wms_url"      varchar(512) COLLATE "pg_catalog"."default",                             -- WMS访问地址
    "geoserver_wms_max_zoom" int4                                                DEFAULT 18,          -- 最大缩放级别
    "geoserver_wms_min_zoom" int4                                                DEFAULT 0,           -- 最小缩放级别
    "other_params"           jsonb                                               DEFAULT '{}'::jsonb, -- 扩展参数
    "status"                 int2                                                DEFAULT 1,           -- 状态：1-正常 0-禁用
    "sort"                   int4                                                DEFAULT 0,           -- 排序号
    "remark"                 varchar(500) COLLATE "pg_catalog"."default"         DEFAULT '',          -- 备注
    "create_time"            timestamp(6)                                        DEFAULT CURRENT_TIMESTAMP,
    "create_by"              varchar(64) COLLATE "pg_catalog"."default" NOT NULL,
    "update_time"            timestamp(6)                                        DEFAULT CURRENT_TIMESTAMP,
    "update_by"              varchar(64) COLLATE "pg_catalog"."default" NOT NULL
);

-- 所有者
ALTER TABLE "public"."tb_wms_service"
    OWNER TO "postgres";

-- 字段注释
COMMENT ON COLUMN "public"."tb_wms_service"."id" IS '主键ID';
COMMENT ON COLUMN "public"."tb_wms_service"."parent_id" IS '父节点ID，0=顶级分组';
COMMENT ON COLUMN "public"."tb_wms_service"."node_type" IS '节点类型：1-服务分组 2-WMS服务实例';
COMMENT ON COLUMN "public"."tb_wms_service"."name" IS '名称：分组名称/服务名称';
COMMENT ON COLUMN "public"."tb_wms_service"."style_name" IS '样式名称（SLD样式名称）';
COMMENT ON COLUMN "public"."tb_wms_service"."service_params" IS '服务参数，JSON格式';
COMMENT ON COLUMN "public"."tb_wms_service"."geoserver_workspace" IS 'GeoServer工作区名称';
COMMENT ON COLUMN "public"."tb_wms_service"."geoserver_layer_name" IS 'GeoServer图层名称';
COMMENT ON COLUMN "public"."tb_wms_service"."geoserver_wms_url" IS 'WMS服务访问URL';
COMMENT ON COLUMN "public"."tb_wms_service"."geoserver_wms_max_zoom" IS '最大缩放级别';
COMMENT ON COLUMN "public"."tb_wms_service"."geoserver_wms_min_zoom" IS '最小缩放级别';
COMMENT ON COLUMN "public"."tb_wms_service"."other_params" IS '其他扩展参数，JSON格式';
COMMENT ON COLUMN "public"."tb_wms_service"."status" IS '状态：1-正常，0-禁用';
COMMENT ON COLUMN "public"."tb_wms_service"."sort" IS '排序序号，数字越小越靠前';
COMMENT ON COLUMN "public"."tb_wms_service"."remark" IS '备注信息';
COMMENT ON COLUMN "public"."tb_wms_service"."create_time" IS '创建时间';
COMMENT ON COLUMN "public"."tb_wms_service"."create_by" IS '创建人';
COMMENT ON COLUMN "public"."tb_wms_service"."update_time" IS '更新时间';
COMMENT ON COLUMN "public"."tb_wms_service"."update_by" IS '更新人';
COMMENT ON TABLE "public"."tb_wms_service" IS 'WMS服务统一表 - 存储服务分组与GeoServer WMS服务实例信息';

-- 土壤养分含量汇总
CREATE TABLE public.tb_soil_nutrient
(
    id                  bigint PRIMARY KEY NOT NULL,
    raw_no              bigint,
    admin_code_no       varchar(32)  DEFAULT NULL,
    longitude           numeric(12, 7),
    latitude            numeric(12, 7),
    ph                  numeric(5, 2),
    organic_matter_g_kg numeric(10, 4),
    alkali_n_mg_kg      numeric(10, 4),
    available_k_mg_kg   numeric(10, 4),
    available_p_mg_kg   numeric(10, 4),
    total_n_g_kg        numeric(10, 4),
    total_k_g_kg        numeric(10, 4),
    total_p_g_kg        numeric(10, 4),
    tx                  integer,
    ty                  integer,
    create_by           bigint,
    create_time         timestamp(6),
    update_by           bigint,
    update_time         timestamp(6),
    remark              varchar(512) DEFAULT NULL
);

COMMENT ON TABLE public.tb_soil_nutrient IS '土壤养分含量汇总表';
COMMENT ON COLUMN public.tb_soil_nutrient.id IS '主键ID（雪花算法）';
COMMENT ON COLUMN public.tb_soil_nutrient.raw_no IS '原始编号';
COMMENT ON COLUMN public.tb_soil_nutrient.admin_code_no IS '行政区划加编号';
COMMENT ON COLUMN public.tb_soil_nutrient.longitude IS '经度（x）';
COMMENT ON COLUMN public.tb_soil_nutrient.latitude IS '纬度（y）';
COMMENT ON COLUMN public.tb_soil_nutrient.ph IS '土壤pH值';
COMMENT ON COLUMN public.tb_soil_nutrient.organic_matter_g_kg IS '有机质(g/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.alkali_n_mg_kg IS '碱解氮(mg/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.available_k_mg_kg IS '速效钾(mg/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.available_p_mg_kg IS '有效磷(mg/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.total_n_g_kg IS '全氮(g/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.total_k_g_kg IS '全钾(g/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.total_p_g_kg IS '全磷(g/kg)';
COMMENT ON COLUMN public.tb_soil_nutrient.tx IS '投影坐标X';
COMMENT ON COLUMN public.tb_soil_nutrient.ty IS '投影坐标Y';
COMMENT ON COLUMN public.tb_soil_nutrient.create_by IS '创建者';
COMMENT ON COLUMN public.tb_soil_nutrient.create_time IS '创建时间';
COMMENT ON COLUMN public.tb_soil_nutrient.update_by IS '更新者';
COMMENT ON COLUMN public.tb_soil_nutrient.update_time IS '更新时间';
COMMENT ON COLUMN public.tb_soil_nutrient.remark IS '备注';
