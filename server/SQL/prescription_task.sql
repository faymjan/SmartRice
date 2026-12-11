-- 处方生成模块表结构
-- 文档：CODE/docs/prescription-gen/方案设计.md
-- 主键 ID 由业务侧雪花算法生成
-- 状态：✅ 已执行落库

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------------
-- 处方任务主表
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_prescription_task
(
    id                      bigint       NOT NULL,
    task_name               varchar(128) NOT NULL,
    task_desc               varchar(512) DEFAULT '',
    status                  varchar(32)  NOT NULL DEFAULT 'draft',
    -- draft | scene_ready | running | success | failed

    algorithm_mode          varchar(32)  NOT NULL,
    -- satellite | rgb | uav_multispectral

    -- 关联田块（可选快照）
    field_count             int          NOT NULL DEFAULT 0,
    total_area              numeric      NOT NULL DEFAULT 0,

    -- 空间
    aoi_geom                geometry,
    aoi_geojson             jsonb,
    rep_location            varchar(256) DEFAULT '',

    -- 业务入参快照（农学/肥料/日期等，按模式不同）
    input_params            jsonb        NOT NULL DEFAULT '{}'::jsonb,

    -- 卫星模式：候选景检索
    scene_search_status     varchar(32)  DEFAULT NULL,
    -- idle | searching | ready | failed
    candidate_scenes        jsonb        DEFAULT NULL,
    selected_scene_id       varchar(128) DEFAULT NULL,

    -- 算法任务关联
    algorithm_task_id       varchar(64)  DEFAULT NULL,
    algorithm_report_id     varchar(64)  DEFAULT NULL,

    -- 结果
    execution_mode          varchar(32)  DEFAULT NULL,
    -- quantitative | qualitative（卫星模式决策结果）
    result_summary          jsonb        DEFAULT NULL,
    result_json             jsonb        DEFAULT NULL,
    artifact_manifest       jsonb        DEFAULT NULL,
    error_message           varchar(1024) DEFAULT NULL,

    -- 进度（轮询缓存）
    progress                int          DEFAULT NULL,
    progress_message        varchar(512) DEFAULT NULL,

    analyze_start_time      timestamp(6),
    analyze_end_time        timestamp(6),

    create_time             timestamp(6),
    update_time             timestamp(6),
    create_by               varchar(255),
    update_by               varchar(255),
    remark                  varchar(512),

    CONSTRAINT tb_prescription_task_pkey PRIMARY KEY (id)
);

COMMENT ON TABLE public.tb_prescription_task IS '施肥处方任务主表';
COMMENT ON COLUMN public.tb_prescription_task.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_prescription_task.task_name IS '任务名称，列表主标题';
COMMENT ON COLUMN public.tb_prescription_task.task_desc IS '任务描述';
COMMENT ON COLUMN public.tb_prescription_task.status IS '状态：draft-草稿 scene_ready-已检索影像 running-生成中 success-成功 failed-失败';
COMMENT ON COLUMN public.tb_prescription_task.algorithm_mode IS '算法模式：satellite-卫星处方 rgb-RGB影像 uav_multispectral-无人机多光谱';
COMMENT ON COLUMN public.tb_prescription_task.field_count IS '关联田块数量快照';
COMMENT ON COLUMN public.tb_prescription_task.total_area IS '关联田块总面积快照，单位：平方米';
COMMENT ON COLUMN public.tb_prescription_task.aoi_geom IS '感兴趣区域几何，EPSG:4326';
COMMENT ON COLUMN public.tb_prescription_task.aoi_geojson IS 'AOI GeoJSON 快照（Polygon 或 FeatureCollection）';
COMMENT ON COLUMN public.tb_prescription_task.rep_location IS '代表地点描述（田块名称拼接等）';
COMMENT ON COLUMN public.tb_prescription_task.input_params IS '业务入参 JSON 快照（农学/肥料/日期等，按算法模式不同）';
COMMENT ON COLUMN public.tb_prescription_task.scene_search_status IS '卫星候选景检索子状态：idle-未检索 searching-检索中 ready-已就绪 failed-检索失败';
COMMENT ON COLUMN public.tb_prescription_task.candidate_scenes IS '卫星候选景列表 JSON（STAC 检索结果缓存，供前端列表展示与选景）';
COMMENT ON COLUMN public.tb_prescription_task.selected_scene_id IS '用户选中的卫星影像景 ID（提交生成时作为 preferred_scene_id）';
COMMENT ON COLUMN public.tb_prescription_task.algorithm_task_id IS '算法异步任务 ID（rgb/uav 的 task_id；卫星同步模式可为空）';
COMMENT ON COLUMN public.tb_prescription_task.algorithm_report_id IS '算法报告/产物组 ID（算法侧 report_id 或 task_basename）';
COMMENT ON COLUMN public.tb_prescription_task.execution_mode IS '处方执行模式：quantitative-定量 qualitative-定性（主要卫星模式决策结果）';
COMMENT ON COLUMN public.tb_prescription_task.result_summary IS '结果摘要 JSON（统计、图例、模式决策、质量追踪等）';
COMMENT ON COLUMN public.tb_prescription_task.result_json IS '完整算法结果 JSON（可选，体积大时可仅存摘要与 manifest）';
COMMENT ON COLUMN public.tb_prescription_task.artifact_manifest IS '产物清单 JSON（tif/png/zip/pdf/瓦片等 Spring 代理下载路径）';
COMMENT ON COLUMN public.tb_prescription_task.error_message IS '失败原因描述';
COMMENT ON COLUMN public.tb_prescription_task.progress IS '分析进度百分比 0-100（轮询缓存）';
COMMENT ON COLUMN public.tb_prescription_task.progress_message IS '进度说明文案（轮询缓存）';
COMMENT ON COLUMN public.tb_prescription_task.analyze_start_time IS '处方生成开始时间';
COMMENT ON COLUMN public.tb_prescription_task.analyze_end_time IS '处方生成结束时间';
COMMENT ON COLUMN public.tb_prescription_task.create_time IS '创建时间';
COMMENT ON COLUMN public.tb_prescription_task.update_time IS '更新时间';
COMMENT ON COLUMN public.tb_prescription_task.create_by IS '创建人';
COMMENT ON COLUMN public.tb_prescription_task.update_by IS '更新人';
COMMENT ON COLUMN public.tb_prescription_task.remark IS '备注';

CREATE INDEX idx_prescription_task_status ON public.tb_prescription_task (status);
CREATE INDEX idx_prescription_task_mode ON public.tb_prescription_task (algorithm_mode);
CREATE INDEX idx_prescription_task_create_time ON public.tb_prescription_task (create_time DESC);

-- ---------------------------------------------------------------------------
-- 处方任务与田块关联表（可选）
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_prescription_task_field
(
    id          bigint  NOT NULL,
    task_id     bigint  NOT NULL,
    field_id    bigint  NOT NULL,
    field_name  varchar(255) DEFAULT '',
    field_code  varchar(255) DEFAULT '',
    crop_type   varchar(512) DEFAULT '',
    area        numeric NOT NULL DEFAULT 0,
    sort        int     NOT NULL DEFAULT 0,
    create_time timestamp(6),
    update_time timestamp(6),
    create_by   varchar(255),
    update_by   varchar(255),
    remark      varchar(512),

    CONSTRAINT tb_prescription_task_field_pkey PRIMARY KEY (id),
    CONSTRAINT uk_prescription_task_field UNIQUE (task_id, field_id)
);

COMMENT ON TABLE public.tb_prescription_task_field IS '处方任务关联田块快照';
COMMENT ON COLUMN public.tb_prescription_task_field.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_prescription_task_field.task_id IS '处方任务 ID，关联 tb_prescription_task.id';
COMMENT ON COLUMN public.tb_prescription_task_field.field_id IS '田块 ID，关联 tb_soil_field.id';
COMMENT ON COLUMN public.tb_prescription_task_field.field_name IS '田块名称快照';
COMMENT ON COLUMN public.tb_prescription_task_field.field_code IS '田块编码快照';
COMMENT ON COLUMN public.tb_prescription_task_field.crop_type IS '作物类型快照，字典 sys_crop_type';
COMMENT ON COLUMN public.tb_prescription_task_field.area IS '田块面积快照，单位：平方米';
COMMENT ON COLUMN public.tb_prescription_task_field.sort IS '排序序号';
COMMENT ON COLUMN public.tb_prescription_task_field.create_time IS '创建时间';
COMMENT ON COLUMN public.tb_prescription_task_field.update_time IS '更新时间';
COMMENT ON COLUMN public.tb_prescription_task_field.create_by IS '创建人';
COMMENT ON COLUMN public.tb_prescription_task_field.update_by IS '更新人';
COMMENT ON COLUMN public.tb_prescription_task_field.remark IS '备注';

CREATE INDEX idx_prescription_task_field_task_id ON public.tb_prescription_task_field (task_id);
CREATE INDEX idx_prescription_task_field_field_id ON public.tb_prescription_task_field (field_id);

-- ---------------------------------------------------------------------------
-- 处方任务上传文件表（RGB / 多光谱）
-- ---------------------------------------------------------------------------
CREATE TABLE public.tb_prescription_task_file
(
    id              bigint       NOT NULL,
    task_id         bigint       NOT NULL,
    file_role       varchar(32)  NOT NULL,
    -- image | image_r | image_g | image_b | image_re | image_nir | boundary
    original_name   varchar(512) NOT NULL DEFAULT '',
    storage_path    varchar(1024) NOT NULL DEFAULT '',
    file_size       bigint       DEFAULT 0,
    mime_type       varchar(128) DEFAULT '',
    create_time     timestamp(6),
    update_time     timestamp(6),
    create_by       varchar(255),
    update_by       varchar(255),
    remark          varchar(512),

    CONSTRAINT tb_prescription_task_file_pkey PRIMARY KEY (id)
);

COMMENT ON TABLE public.tb_prescription_task_file IS '处方任务上传影像/边界文件索引';
COMMENT ON COLUMN public.tb_prescription_task_file.id IS '主键 ID（雪花算法）';
COMMENT ON COLUMN public.tb_prescription_task_file.task_id IS '处方任务 ID，关联 tb_prescription_task.id';
COMMENT ON COLUMN public.tb_prescription_task_file.file_role IS '文件角色：image-主影像 image_r/g/b/re/nir-分波段 boundary-田块边界 zip';
COMMENT ON COLUMN public.tb_prescription_task_file.original_name IS '上传原始文件名';
COMMENT ON COLUMN public.tb_prescription_task_file.storage_path IS '服务端存储路径（本地目录或对象存储 key）';
COMMENT ON COLUMN public.tb_prescription_task_file.file_size IS '文件大小，单位：字节';
COMMENT ON COLUMN public.tb_prescription_task_file.mime_type IS 'MIME 类型，如 image/tiff、application/zip';
COMMENT ON COLUMN public.tb_prescription_task_file.create_time IS '创建时间';
COMMENT ON COLUMN public.tb_prescription_task_file.update_time IS '更新时间';
COMMENT ON COLUMN public.tb_prescription_task_file.create_by IS '创建人';
COMMENT ON COLUMN public.tb_prescription_task_file.update_by IS '更新人';
COMMENT ON COLUMN public.tb_prescription_task_file.remark IS '备注';

CREATE INDEX idx_prescription_task_file_task_id ON public.tb_prescription_task_file (task_id);
