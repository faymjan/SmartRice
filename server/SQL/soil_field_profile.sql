-- 数字稻田 · 地块展示档案 / 农事记录 / 指标时序
-- 文档：CODE/docs/digital-paddy/地块展示档案与农事记录.md
-- 主键 ID 由业务侧雪花算法生成
-- 依赖：tb_soil_field（public.sql）

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------------
-- 地块展示档案（移动详情页当前展示快照，每地块每季一条）
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_soil_field_profile
(
    id                      bigint        NOT NULL,
    field_id                bigint        NOT NULL,
    season_label            varchar(32)   NOT NULL DEFAULT '',
    is_current              smallint      NOT NULL DEFAULT 0,
    publish_status          varchar(32)   NOT NULL DEFAULT 'draft',

    growth_stages           jsonb         NOT NULL DEFAULT '[]'::jsonb,
    current_growth_stage    varchar(32)   DEFAULT NULL,

    spectral_index          numeric(10, 4),
    lna                     numeric(10, 4),
    lai                     numeric(10, 4),
    leaf_age                numeric(10, 4),
    trait_image_url         varchar(512)  DEFAULT NULL,

    agronomy_desc           text          DEFAULT NULL,

    nitrogen_kg             numeric(10, 2),
    medicine_l              numeric(10, 2),
    irrigation_mm           numeric(10, 2),
    prescription_source     varchar(32)   DEFAULT 'manual',

    create_time             timestamp(6),
    update_time             timestamp(6),
    create_by               varchar(255),
    update_by               varchar(255),
    remark                  varchar(512),

    CONSTRAINT tb_soil_field_profile_pkey PRIMARY KEY (id),
    CONSTRAINT uk_soil_field_profile_season UNIQUE (field_id, season_label),
    CONSTRAINT fk_soil_field_profile_field FOREIGN KEY (field_id)
        REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT
);

COMMENT ON TABLE public.tb_soil_field_profile IS '地块展示档案：移动详情页当前展示快照（非农事台账）';
COMMENT ON COLUMN public.tb_soil_field_profile.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_soil_field_profile.field_id IS '田块 ID，关联 tb_soil_field.id';
COMMENT ON COLUMN public.tb_soil_field_profile.season_label IS '季别标签，如 2026-上、2026下';
COMMENT ON COLUMN public.tb_soil_field_profile.is_current IS '是否当前展示：1-是 0-否；同 field_id 仅一条为 1';
COMMENT ON COLUMN public.tb_soil_field_profile.publish_status IS '发布状态：draft-草稿 published-已发布（公开 API 建议只读 published）';
COMMENT ON COLUMN public.tb_soil_field_profile.growth_stages IS '生长阶段条 JSON，例：[{"code":"1","label":"籽粒灌浆期"}]';
COMMENT ON COLUMN public.tb_soil_field_profile.current_growth_stage IS '当前高亮阶段 code，对应 growth_stages 中某项';
COMMENT ON COLUMN public.tb_soil_field_profile.spectral_index IS '光谱指数（性状信息）';
COMMENT ON COLUMN public.tb_soil_field_profile.lna IS 'LNA（性状信息）';
COMMENT ON COLUMN public.tb_soil_field_profile.lai IS 'LAI（性状信息）';
COMMENT ON COLUMN public.tb_soil_field_profile.leaf_age IS '叶龄（性状信息）';
COMMENT ON COLUMN public.tb_soil_field_profile.trait_image_url IS '遥感缩略图 URL 或对象存储 key';
COMMENT ON COLUMN public.tb_soil_field_profile.agronomy_desc IS '农艺措施展示正文（摘要，非农事明细）';
COMMENT ON COLUMN public.tb_soil_field_profile.nitrogen_kg IS '施氮量展示值，单位：kg/亩';
COMMENT ON COLUMN public.tb_soil_field_profile.medicine_l IS '喷药量展示值，单位：L/亩';
COMMENT ON COLUMN public.tb_soil_field_profile.irrigation_mm IS '灌溉量展示值，单位：mm';
COMMENT ON COLUMN public.tb_soil_field_profile.prescription_source IS '处方展示来源：manual/satellite/rgb/uav';

CREATE INDEX idx_soil_field_profile_field_id ON public.tb_soil_field_profile (field_id);
CREATE INDEX idx_soil_field_profile_current ON public.tb_soil_field_profile (field_id, is_current);
CREATE UNIQUE INDEX uk_soil_field_profile_one_current
    ON public.tb_soil_field_profile (field_id)
    WHERE is_current = 1;

-- ---------------------------------------------------------------------------
-- 农事记录（台账，每地块多条；与展示档案分离）
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_soil_field_farming_record
(
    id                      bigint        NOT NULL,
    field_id                bigint        NOT NULL,
    profile_id              bigint        DEFAULT NULL,
    season_label            varchar(32)   DEFAULT NULL,

    activity_type           varchar(32)   NOT NULL,
    activity_date           date          NOT NULL,
    activity_status         varchar(32)   NOT NULL DEFAULT 'completed',

    title                   varchar(128)  DEFAULT '',
    description             text          DEFAULT NULL,
    growth_stage_code       varchar(32)   DEFAULT NULL,

    nitrogen_kg             numeric(10, 2),
    medicine_l              numeric(10, 2),
    irrigation_mm           numeric(10, 2),
    material_name           varchar(128)  DEFAULT NULL,
    dosage                  numeric(12, 4),
    dosage_unit             varchar(32)   DEFAULT NULL,

    executor                varchar(128)  DEFAULT NULL,
    source                  varchar(32)   NOT NULL DEFAULT 'manual',
    source_ref_id           varchar(64)   DEFAULT NULL,
    attachment_urls         jsonb         NOT NULL DEFAULT '[]'::jsonb,

    create_time             timestamp(6),
    update_time             timestamp(6),
    create_by               varchar(255),
    update_by               varchar(255),
    remark                  varchar(512),

    CONSTRAINT tb_soil_field_farming_record_pkey PRIMARY KEY (id),
    CONSTRAINT fk_soil_field_farming_record_field FOREIGN KEY (field_id)
        REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT,
    CONSTRAINT fk_soil_field_farming_record_profile FOREIGN KEY (profile_id)
        REFERENCES public.tb_soil_field_profile (id) ON DELETE RESTRICT
);

COMMENT ON TABLE public.tb_soil_field_farming_record IS '地块农事记录台账（作业事件，非移动详情快照）';
COMMENT ON COLUMN public.tb_soil_field_farming_record.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_soil_field_farming_record.field_id IS '田块 ID，关联 tb_soil_field.id';
COMMENT ON COLUMN public.tb_soil_field_farming_record.profile_id IS '可选，关联 tb_soil_field_profile.id（当季档案）';
COMMENT ON COLUMN public.tb_soil_field_farming_record.season_label IS '季别标签，与 profile 对齐';
COMMENT ON COLUMN public.tb_soil_field_farming_record.activity_type IS '农事类型，字典 sys_farming_activity_type';
COMMENT ON COLUMN public.tb_soil_field_farming_record.activity_date IS '计划或实际作业日期';
COMMENT ON COLUMN public.tb_soil_field_farming_record.activity_status IS '状态：planned/completed/cancelled，字典 sys_farming_activity_status';
COMMENT ON COLUMN public.tb_soil_field_farming_record.title IS '记录标题';
COMMENT ON COLUMN public.tb_soil_field_farming_record.description IS '作业详细说明';
COMMENT ON COLUMN public.tb_soil_field_farming_record.growth_stage_code IS '作业时生育期 code';
COMMENT ON COLUMN public.tb_soil_field_farming_record.nitrogen_kg IS '本次施氮量，单位：kg/亩';
COMMENT ON COLUMN public.tb_soil_field_farming_record.medicine_l IS '本次喷药量，单位：L/亩';
COMMENT ON COLUMN public.tb_soil_field_farming_record.irrigation_mm IS '本次灌溉量，单位：mm';
COMMENT ON COLUMN public.tb_soil_field_farming_record.material_name IS '农资名称';
COMMENT ON COLUMN public.tb_soil_field_farming_record.dosage IS '农资剂量数值';
COMMENT ON COLUMN public.tb_soil_field_farming_record.dosage_unit IS '农资剂量单位';
COMMENT ON COLUMN public.tb_soil_field_farming_record.executor IS '执行人/班组';
COMMENT ON COLUMN public.tb_soil_field_farming_record.source IS '来源：manual/prescription_task/planting_plan，字典 sys_farming_record_source';
COMMENT ON COLUMN public.tb_soil_field_farming_record.source_ref_id IS '关联外部任务 ID';
COMMENT ON COLUMN public.tb_soil_field_farming_record.attachment_urls IS '附件 URL 列表 JSON';

CREATE INDEX idx_soil_field_farming_record_field_id ON public.tb_soil_field_farming_record (field_id);
CREATE INDEX idx_soil_field_farming_record_profile_id ON public.tb_soil_field_farming_record (profile_id);
CREATE INDEX idx_soil_field_farming_record_date ON public.tb_soil_field_farming_record (field_id, activity_date DESC);
CREATE INDEX idx_soil_field_farming_record_type ON public.tb_soil_field_farming_record (field_id, activity_type);

-- ---------------------------------------------------------------------------
-- 地块指标时序（历史分析折线图）
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_soil_field_metric_history
(
    id                      bigint        NOT NULL,
    field_id                bigint        NOT NULL,
    profile_id              bigint        DEFAULT NULL,
    season_label            varchar(32)   DEFAULT NULL,

    metric_code             varchar(32)   NOT NULL,
    obs_date                date          NOT NULL,
    metric_value            numeric(12, 4) NOT NULL,

    create_time             timestamp(6),
    update_time             timestamp(6),
    create_by               varchar(255),
    update_by               varchar(255),
    remark                  varchar(512),

    CONSTRAINT tb_soil_field_metric_history_pkey PRIMARY KEY (id),
    CONSTRAINT uk_soil_field_metric_history UNIQUE (field_id, metric_code, obs_date),
    CONSTRAINT fk_soil_field_metric_history_field FOREIGN KEY (field_id)
        REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT,
    CONSTRAINT fk_soil_field_metric_history_profile FOREIGN KEY (profile_id)
        REFERENCES public.tb_soil_field_profile (id) ON DELETE RESTRICT
);

COMMENT ON TABLE public.tb_soil_field_metric_history IS '地块指标时序：移动详情历史分析折线图';
COMMENT ON COLUMN public.tb_soil_field_metric_history.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_soil_field_metric_history.field_id IS '田块 ID，关联 tb_soil_field.id';
COMMENT ON COLUMN public.tb_soil_field_metric_history.profile_id IS '可选，关联 tb_soil_field_profile.id';
COMMENT ON COLUMN public.tb_soil_field_metric_history.season_label IS '季别标签';
COMMENT ON COLUMN public.tb_soil_field_metric_history.metric_code IS '指标编码，字典 sys_field_metric';
COMMENT ON COLUMN public.tb_soil_field_metric_history.obs_date IS '观测日期';
COMMENT ON COLUMN public.tb_soil_field_metric_history.metric_value IS '指标数值';

CREATE INDEX idx_soil_field_metric_history_query
    ON public.tb_soil_field_metric_history (field_id, metric_code, obs_date);

-- ---------------------------------------------------------------------------
-- 字典：历史分析指标 sys_field_metric
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010001, '地块历史分析指标', 'sys_field_metric', NOW(), '移动详情历史分析 Tab'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_field_metric');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010101, 1, '叶龄', 'leaf_age', 'sys_field_metric', 'Y', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_field_metric' AND dict_value = 'leaf_age');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010102, 2, 'LAI', 'lai', 'sys_field_metric', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_field_metric' AND dict_value = 'lai');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010103, 3, 'LNI', 'lni', 'sys_field_metric', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_field_metric' AND dict_value = 'lni');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010104, 4, '光谱指数', 'spectral_index', 'sys_field_metric', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_field_metric' AND dict_value = 'spectral_index');

-- ---------------------------------------------------------------------------
-- 字典：农事类型 sys_farming_activity_type
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010002, '农事类型', 'sys_farming_activity_type', NOW(), '地块农事记录 activity_type'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_farming_activity_type');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010201, 1, '施肥', 'fertilize', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'fertilize');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010202, 2, '喷药', 'spray', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'spray');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010203, 3, '灌溉', 'irrigate', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'irrigate');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010204, 4, '搁田/排水', 'drain', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'drain');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010205, 5, '收获', 'harvest', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'harvest');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010206, 6, '田间调查', 'survey', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'survey');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010207, 99, '其他', 'other', 'sys_farming_activity_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_type' AND dict_value = 'other');

-- ---------------------------------------------------------------------------
-- 字典：农事状态 sys_farming_activity_status
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010003, '农事状态', 'sys_farming_activity_status', NOW(), '地块农事记录 activity_status'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_farming_activity_status');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010301, 1, '计划', 'planned', 'sys_farming_activity_status', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_status' AND dict_value = 'planned');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010302, 2, '已完成', 'completed', 'sys_farming_activity_status', 'Y', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_status' AND dict_value = 'completed');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010303, 3, '已取消', 'cancelled', 'sys_farming_activity_status', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_activity_status' AND dict_value = 'cancelled');

-- ---------------------------------------------------------------------------
-- 字典：记录来源 sys_farming_record_source
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010004, '农事记录来源', 'sys_farming_record_source', NOW(), '农事记录与展示档案来源'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_farming_record_source');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010401, 1, '手动录入', 'manual', 'sys_farming_record_source', 'Y', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'manual');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010402, 2, '处方任务', 'prescription_task', 'sys_farming_record_source', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'prescription_task');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010403, 3, '种植方案', 'planting_plan', 'sys_farming_record_source', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'planting_plan');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010404, 4, '卫星处方', 'satellite', 'sys_farming_record_source', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'satellite');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010405, 5, 'RGB处方', 'rgb', 'sys_farming_record_source', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'rgb');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010406, 6, '无人机处方', 'uav', 'sys_farming_record_source', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_farming_record_source' AND dict_value = 'uav');

-- ---------------------------------------------------------------------------
-- 字典：展示档案发布状态 sys_profile_publish_status
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010005, '展示档案发布状态', 'sys_profile_publish_status', NOW(), 'tb_soil_field_profile.publish_status'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_profile_publish_status');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010501, 1, '草稿', 'draft', 'sys_profile_publish_status', 'Y', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_profile_publish_status' AND dict_value = 'draft');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010502, 2, '已发布', 'published', 'sys_profile_publish_status', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_profile_publish_status' AND dict_value = 'published');

-- ---------------------------------------------------------------------------
-- 手动录入示例（按需取消注释，id 请替换为雪花 ID）
-- ---------------------------------------------------------------------------
/*
-- 1) 为地块 95 创建当前季展示档案
INSERT INTO tb_soil_field_profile (
    id, field_id, season_label, is_current, publish_status,
    growth_stages, current_growth_stage,
    spectral_index, lna, lai, leaf_age,
    agronomy_desc, nitrogen_kg, medicine_l, irrigation_mm,
    prescription_source, create_time, update_time
) VALUES (
    1888888888888020001, 95, '2026-上', 1, 'published',
    '[{"code":"1","label":"籽粒灌浆期"},{"code":"2","label":"籽粒灌浆充实期"},{"code":"3","label":"成熟收获期"}]'::jsonb,
    '2',
    0.22, 16.50, 1.63, 6.58,
    '稻田及时落干搁田，多次轻搁，搁田到硬板……', 0, 6.83, 0,
    'manual', NOW(), NOW()
);

-- 2) 追加一条农事记录（台账）
INSERT INTO tb_soil_field_farming_record (
    id, field_id, profile_id, season_label,
    activity_type, activity_date, activity_status,
    title, description, medicine_l, source, create_time, update_time
) VALUES (
    1888888888888020002, 95, 1888888888888020001, '2026-上',
    'spray', '2026-06-10', 'completed',
    '分蘖期防虫', '按推荐剂量完成叶面施药', 6.83, 'manual', NOW(), NOW()
);

-- 3) 录入历史分析时序（叶龄）
INSERT INTO tb_soil_field_metric_history (id, field_id, metric_code, obs_date, metric_value, create_time)
VALUES
    (1888888888888020101, 95, 'leaf_age', '2026-01-28', 8.20, NOW()),
    (1888888888888020102, 95, 'leaf_age', '2026-02-27', 5.30, NOW()),
    (1888888888888020103, 95, 'leaf_age', '2026-03-14', 6.70, NOW());
*/

-- ---------------------------------------------------------------------------
-- 字典：处方生成算法类型 sys_prescription_gen_algorithm_type
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888010006, '处方生成算法类型', 'sys_prescription_gen_algorithm_type', NOW(), '处方生成算法模式：卫星/RGB/无人机多光谱'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_prescription_gen_algorithm_type');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010601, 1, '卫星处方', 'satellite', 'sys_prescription_gen_algorithm_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_prescription_gen_algorithm_type' AND dict_value = 'satellite');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010602, 2, 'RGB影像', 'rgb', 'sys_prescription_gen_algorithm_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_prescription_gen_algorithm_type' AND dict_value = 'rgb');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888010603, 3, '无人机多光谱', 'uav_multispectral', 'sys_prescription_gen_algorithm_type', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_prescription_gen_algorithm_type' AND dict_value = 'uav_multispectral');

-- ---------------------------------------------------------------------------
-- 基础通用字典（前端下拉依赖，缺失会导致对应选项空白）
-- ---------------------------------------------------------------------------
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010007, '作物类型', 'sys_crop_type', NOW(), '作物类型' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_crop_type');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010701,1,'水稻','1','sys_crop_type','Y',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_crop_type' AND dict_value='1');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010702,2,'小麦','2','sys_crop_type','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_crop_type' AND dict_value='2');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010703,3,'玉米','3','sys_crop_type','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_crop_type' AND dict_value='3');

INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010008, '通用状态', 'sys_status', NOW(), '通用状态：正常/停用' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_status');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010801,1,'正常','0','sys_status','Y',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_status' AND dict_value='0');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010802,2,'停用','1','sys_status','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_status' AND dict_value='1');

INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010009, '是否', 'sys_yes_no', NOW(), '是否：是/否' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_yes_no');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010901,1,'是','Y','sys_yes_no','Y',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_yes_no' AND dict_value='Y');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888010902,2,'否','N','sys_yes_no','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_yes_no' AND dict_value='N');

INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010010, '用户性别', 'sys_user_gender', NOW(), '用户性别：男/女' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_user_gender');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011001,1,'男','0','sys_user_gender','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_gender' AND dict_value='0');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011002,2,'女','1','sys_user_gender','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_gender' AND dict_value='1');

INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010011, '用户角色', 'sys_user_role', NOW(), '用户角色：管理员/普通用户' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_user_role');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011101,1,'管理员','ADMIN','sys_user_role','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_role' AND dict_value='ADMIN');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011102,2,'普通用户','COMMON','sys_user_role','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_role' AND dict_value='COMMON');

INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark) SELECT 1888888888888010012, '用户状态', 'sys_user_status', NOW(), '用户状态：正常/停用' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type='sys_user_status');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011201,1,'正常','0','sys_user_status','Y',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_status' AND dict_value='0');
INSERT INTO sys_dict_data (dict_code,dict_sort,dict_label,dict_value,dict_type,is_default,create_time,status) SELECT 1888888888888011202,2,'停用','1','sys_user_status','N',NOW(),'1' WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type='sys_user_status' AND dict_value='1');
