-- 种植规划模块表结构
-- 文档：CODE/docs/planting-plan/方案设计.md
-- 主键 ID 由业务侧雪花算法生成

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------------
-- 种植方案主表
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_planting_plan
(
    id                  bigint       NOT NULL,
    plan_name           varchar(128) NOT NULL,
    plan_desc           varchar(512) DEFAULT '',
    status              varchar(32)  NOT NULL DEFAULT 'draft',

    field_count         int          NOT NULL DEFAULT 0,
    total_area          numeric      NOT NULL DEFAULT 0,
    primary_crop_type   varchar(512) DEFAULT NULL,

    selection_geom      geometry,
    rep_longitude       numeric,
    rep_latitude        numeric,
    rep_location        varchar(256) DEFAULT '',

    input_params        jsonb        NOT NULL DEFAULT '{}'::jsonb,
    algorithm_task_id   varchar(64)  DEFAULT NULL,
    algorithm_report_id varchar(64)  DEFAULT NULL,
    pdf_object_key      varchar(512) DEFAULT NULL,
    execution_storage_namespace varchar(512) DEFAULT NULL,
    result_summary      jsonb        DEFAULT NULL,
    result_json         jsonb        DEFAULT NULL,
    error_message       varchar(1024) DEFAULT NULL,

    analyze_start_time  timestamp(6),
    analyze_end_time    timestamp(6),

    create_time         timestamp(6),
    update_time         timestamp(6),
    create_by           varchar(255),
    update_by           varchar(255),
    remark              varchar(512),

    CONSTRAINT tb_planting_plan_pkey PRIMARY KEY (id)
);

COMMENT ON TABLE public.tb_planting_plan IS '种植方案主表';
COMMENT ON COLUMN public.tb_planting_plan.plan_name IS '方案名称';
COMMENT ON COLUMN public.tb_planting_plan.plan_desc IS '方案描述';
COMMENT ON COLUMN public.tb_planting_plan.status IS '状态：draft-草稿 running-分析中 success-成功 failed-失败';
COMMENT ON COLUMN public.tb_planting_plan.field_count IS '关联田块数量快照';
COMMENT ON COLUMN public.tb_planting_plan.total_area IS '关联田块总面积快照，单位：平方米';
COMMENT ON COLUMN public.tb_planting_plan.primary_crop_type IS '代表作物类型，字典 sys_crop_type';
COMMENT ON COLUMN public.tb_planting_plan.selection_geom IS '框选范围，EPSG:4326';
COMMENT ON COLUMN public.tb_planting_plan.rep_longitude IS '算法代表点经度';
COMMENT ON COLUMN public.tb_planting_plan.rep_latitude IS '算法代表点纬度';
COMMENT ON COLUMN public.tb_planting_plan.rep_location IS '算法地点描述';
COMMENT ON COLUMN public.tb_planting_plan.input_params IS '算法入参 JSON 快照';
COMMENT ON COLUMN public.tb_planting_plan.algorithm_task_id IS 'cultivation_algorithm 异步任务 ID';
COMMENT ON COLUMN public.tb_planting_plan.algorithm_report_id IS 'cultivation_algorithm 报告 ID';
COMMENT ON COLUMN public.tb_planting_plan.pdf_object_key IS 'MinIO PDF 对象键，如 planting-plan/{id}/result_plan.pdf';
COMMENT ON COLUMN public.tb_planting_plan.execution_storage_namespace IS '创建/推进该任务的对象存储 bucket@endpoint；防止多个本地运行实例争抢同一 DB 任务';
COMMENT ON COLUMN public.tb_planting_plan.result_summary IS '结果摘要 JSON';
COMMENT ON COLUMN public.tb_planting_plan.result_json IS '完整结果 JSON（可选）';

CREATE INDEX idx_planting_plan_status ON public.tb_planting_plan (status);
CREATE INDEX idx_planting_plan_create_time ON public.tb_planting_plan (create_time DESC);

-- ---------------------------------------------------------------------------
-- 种植方案与田块关联表
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_planting_plan_field
(
    id          bigint  NOT NULL,
    plan_id     bigint  NOT NULL,
    field_id    bigint  NOT NULL,
    field_name  varchar(255) DEFAULT '',
    field_code  varchar(255) DEFAULT '',
    crop_type   varchar(512) DEFAULT '',
    area        numeric NOT NULL DEFAULT 0,
    sort        int     NOT NULL DEFAULT 0,
    create_time         timestamp(6),
    update_time         timestamp(6),
    create_by           varchar(255),
    update_by           varchar(255),
    remark              varchar(512),

    CONSTRAINT tb_planting_plan_field_pkey PRIMARY KEY (id),
    CONSTRAINT uk_planting_plan_field UNIQUE (plan_id, field_id)
);

COMMENT ON TABLE public.tb_planting_plan_field IS '种植方案关联田块';
COMMENT ON COLUMN public.tb_planting_plan_field.plan_id IS '种植方案 ID';
COMMENT ON COLUMN public.tb_planting_plan_field.field_id IS '田块 ID，关联 tb_soil_field.id';
COMMENT ON COLUMN public.tb_planting_plan_field.area IS '田块面积快照，单位：平方米';

CREATE INDEX idx_planting_plan_field_plan_id ON public.tb_planting_plan_field (plan_id);
CREATE INDEX idx_planting_plan_field_field_id ON public.tb_planting_plan_field (field_id);
