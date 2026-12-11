-- 水稻生育期模板（沙盘【水稻生育期】面板统一管理）
-- 文档：CODE/docs/digital-paddy/地块展示档案与农事记录.md
-- 与 tb_soil_field_profile 独立：profile 仍为地块级快照，本表为全局/作物级阶段模板

SET client_encoding = 'UTF8';

CREATE TABLE public.tb_growth_stage_template
(
    id                  bigint        NOT NULL,
    template_key        varchar(64)   NOT NULL,
    template_name       varchar(128)  NOT NULL,
    crop_type           varchar(32)   NOT NULL DEFAULT '1',
    is_default          smallint      NOT NULL DEFAULT 0,
    is_enabled          smallint      NOT NULL DEFAULT 1,
    current_stage_code  varchar(32)   DEFAULT NULL,
    stages              jsonb         NOT NULL DEFAULT '[]'::jsonb,
    create_time         timestamp(6),
    update_time         timestamp(6),
    create_by           varchar(255),
    update_by           varchar(255),
    remark              varchar(512),

    CONSTRAINT tb_growth_stage_template_pkey PRIMARY KEY (id),
    CONSTRAINT uk_growth_stage_template_key UNIQUE (template_key)
);

COMMENT ON TABLE public.tb_growth_stage_template IS '生育期模板：沙盘水稻生育期面板统一配置（非农块档案）';
COMMENT ON COLUMN public.tb_growth_stage_template.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_growth_stage_template.template_key IS '模板唯一键，如 rice_standard_v1';
COMMENT ON COLUMN public.tb_growth_stage_template.template_name IS '模板显示名称';
COMMENT ON COLUMN public.tb_growth_stage_template.crop_type IS '作物类型字典值，与 tb_soil_field.crop_type 对齐，水稻默认 1';
COMMENT ON COLUMN public.tb_growth_stage_template.is_default IS '是否默认模板：1-是；同 crop_type 仅一条为 1';
COMMENT ON COLUMN public.tb_growth_stage_template.is_enabled IS '是否启用：1-启用 0-禁用';
COMMENT ON COLUMN public.tb_growth_stage_template.current_stage_code IS '沙盘当前高亮阶段 code，对应 stages 中某项';
COMMENT ON COLUMN public.tb_growth_stage_template.stages IS '阶段列表 JSON，例：[{"code":"tillering","label":"分蘖期","duration":"约30天","stageType":"营养生长期","desc":"...","sortOrder":4}]';

CREATE INDEX idx_growth_stage_template_crop ON public.tb_growth_stage_template (crop_type, is_enabled);
CREATE UNIQUE INDEX uk_growth_stage_template_one_default
    ON public.tb_growth_stage_template (crop_type)
    WHERE is_default = 1;

-- 默认水稻标准生育期（与 RiceGrowthTimelinePanel 原硬编码一致）
INSERT INTO public.tb_growth_stage_template (
    id, template_key, template_name, crop_type, is_default, is_enabled,
    current_stage_code, stages, create_time, update_time, remark
)
SELECT
    1888888888888030001,
    'rice_standard_v1',
    '水稻标准生育期',
    '1',
    1,
    1,
    'tillering',
    '[
      {"code":"germination","label":"萌发期","duration":"5-10天","stageType":"营养生长期","desc":"种子吸水萌发，幼根和幼芽开始生长。","sortOrder":1},
      {"code":"seedling","label":"幼苗期","duration":"10-20天","stageType":"营养生长期","desc":"叶片与根系建立，开始稳定光合积累。","sortOrder":2},
      {"code":"transplanting","label":"插秧期","duration":"7-10天","stageType":"营养生长期","desc":"移栽后缓苗，适应田间环境。","sortOrder":3},
      {"code":"tillering","label":"分蘖期","duration":"约30天","stageType":"营养生长期","desc":"分蘖数量增长，是形成有效穗数关键阶段。","sortOrder":4},
      {"code":"jointing","label":"拔节期","duration":"约15天","stageType":"营养生长期","desc":"茎秆快速伸长，营养生长向生殖生长过渡。","sortOrder":5},
      {"code":"booting","label":"孕穗期","duration":"约15天","stageType":"生殖生长期","desc":"幼穗分化发育，决定穗型与潜在产量。","sortOrder":6},
      {"code":"heading","label":"抽穗期","duration":"约15天","stageType":"生殖生长期","desc":"稻穗抽出，进入关键生殖发育窗口。","sortOrder":7},
      {"code":"flowering","label":"扬花期","duration":"15-20天","stageType":"生殖生长期","desc":"授粉受精阶段，直接影响结实率。","sortOrder":8},
      {"code":"grain-filling","label":"灌浆期","duration":"约20天","stageType":"生殖生长期","desc":"籽粒充实成熟，逐步达到收获指标。","sortOrder":9}
    ]'::jsonb,
    NOW(),
    NOW(),
    '沙盘【水稻生育期】默认模板'
WHERE NOT EXISTS (
    SELECT 1 FROM public.tb_growth_stage_template WHERE template_key = 'rice_standard_v1'
);
