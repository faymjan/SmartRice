-- =============================================================================
-- 处方 / 算法账本合并表（busi_ 前缀）
-- -----------------------------------------------------------------------------
-- 用途：新代码落地使用本脚本建表；旧表（tb_* / alg_*）过渡期保留，不在此删除。
-- 执行：在目标库手动执行本文件即可（需 PostGIS：aoi_geom 为 geometry）。
--
-- 合并对照：
--   tb_prescription_task
--     + tb_prescription_artifact_package  → zip_package JSONB
--     + tb_prescription_archive_task      → archive_manifest JSONB
--     + tb_cog_transfer_task              → cog_transfer JSONB
--   → busi_prescription_task
--
--   tb_prescription_task_field            → busi_prescription_task_field
--   tb_prescription_task_file             → busi_prescription_task_file
--
--   alg_analysis_run / alg_rgb_analysis_run / alg_uav_analysis_run
--     + *_run_output（并入 outputs_index）
--   → busi_analysis_run
--
--   alg_map_publish / alg_rgb_map_publish / alg_uav_map_publish
--   → busi_map_publish
--
-- 雪花 ID：应用层生成；接口 JSON 以 string 传递。
-- =============================================================================

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------------
-- 1) 处方任务主表（业务状态机 + ZIP/归档/COG 附属状态）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_prescription_task
(
    id                      bigint        NOT NULL,
    task_name               varchar(128)  NOT NULL,
    task_desc               varchar(512)  DEFAULT '',
    status                  varchar(32)   NOT NULL DEFAULT 'draft',
    -- draft | scene_ready | running | success | failed

    algorithm_mode          varchar(32)   NOT NULL,
    -- satellite | rgb | uav_multispectral

    field_count             int           NOT NULL DEFAULT 0,
    total_area              numeric       NOT NULL DEFAULT 0,

    aoi_geom                geometry,
    aoi_geojson             jsonb,
    rep_location            varchar(256)  DEFAULT '',

    input_params            jsonb         NOT NULL DEFAULT '{}'::jsonb,

    scene_search_status     varchar(32)   DEFAULT NULL,
    -- idle | searching | ready | failed
    candidate_scenes        jsonb         DEFAULT NULL,
    selected_scene_id       varchar(128)  DEFAULT NULL,

    -- 算法关联
    algorithm_run_id        bigint        DEFAULT NULL,
    -- → busi_analysis_run.run_id（最近一次 / 当前 run）
    algorithm_task_id       varchar(64)   DEFAULT NULL,
    -- 算法侧进度键（如 progress UUID）；消息化后可弱化
    algorithm_report_id     varchar(64)   DEFAULT NULL,

    execution_mode          varchar(32)   DEFAULT NULL,
    -- quantitative | qualitative
    result_summary          jsonb         DEFAULT NULL,
    result_json             jsonb         DEFAULT NULL,
    artifact_manifest       jsonb         DEFAULT NULL,
    error_message           varchar(1024) DEFAULT NULL,

    progress                int           DEFAULT NULL,
    progress_message        varchar(512)  DEFAULT NULL,

    -- 原 tb_prescription_artifact_package（按 artifact_type 为 key）
    -- 例：{"zip":{"status":"ready","objectKey":"...","sizeBytes":123,"algorithmRunId":"..."}}
    zip_package             jsonb         NOT NULL DEFAULT '{}'::jsonb,

    -- 原 tb_prescription_archive_task 多行 → 数组或按 archive_type 为 key
    -- 例：{"input_image":{"status":"success","objectKey":"..."},"prescription_tif":{...}}
    archive_manifest        jsonb         NOT NULL DEFAULT '{}'::jsonb,

    -- 原 tb_cog_transfer_task（RGB 输入预览 COG）
    -- 例：{"status":"success","progress":100,"cogPath":"...","bbox":[...],...}
    cog_transfer            jsonb         NOT NULL DEFAULT '{}'::jsonb,

    analyze_start_time      timestamp(6),
    analyze_end_time        timestamp(6),

    create_time             timestamp(6),
    update_time             timestamp(6),
    create_by               varchar(255),
    update_by               varchar(255),
    remark                  varchar(512),

    CONSTRAINT busi_prescription_task_pkey PRIMARY KEY (id),
    CONSTRAINT busi_prescription_task_status_check CHECK (
        status = ANY (ARRAY['draft', 'scene_ready', 'running', 'success', 'failed', 'cancelled'])
    ),
    CONSTRAINT busi_prescription_task_mode_check CHECK (
        algorithm_mode = ANY (ARRAY['satellite', 'rgb', 'uav_multispectral'])
    )
);

COMMENT ON TABLE public.busi_prescription_task IS '【合并表】施肥处方任务主表；吸收 ZIP 包/归档项/COG 转换附属状态为 JSONB；过渡期并行于 tb_prescription_task';
COMMENT ON COLUMN public.busi_prescription_task.id IS '主键（雪花）；API 以 string 传递';
COMMENT ON COLUMN public.busi_prescription_task.task_name IS '任务名称，列表主标题';
COMMENT ON COLUMN public.busi_prescription_task.task_desc IS '任务描述';
COMMENT ON COLUMN public.busi_prescription_task.status IS 'draft|scene_ready|running|success|failed|cancelled';
COMMENT ON COLUMN public.busi_prescription_task.algorithm_mode IS 'satellite|rgb|uav_multispectral';
COMMENT ON COLUMN public.busi_prescription_task.field_count IS '关联田块数量快照';
COMMENT ON COLUMN public.busi_prescription_task.total_area IS '关联田块总面积快照（平方米）';
COMMENT ON COLUMN public.busi_prescription_task.aoi_geom IS 'AOI 几何，EPSG:4326';
COMMENT ON COLUMN public.busi_prescription_task.aoi_geojson IS 'AOI GeoJSON 快照';
COMMENT ON COLUMN public.busi_prescription_task.rep_location IS '代表地点描述';
COMMENT ON COLUMN public.busi_prescription_task.input_params IS '业务入参 JSON 快照（农学/肥料等）';
COMMENT ON COLUMN public.busi_prescription_task.scene_search_status IS '卫星候选景检索子状态：idle|searching|ready|failed';
COMMENT ON COLUMN public.busi_prescription_task.candidate_scenes IS '卫星候选景列表 JSON';
COMMENT ON COLUMN public.busi_prescription_task.selected_scene_id IS '选中的卫星景 ID';
COMMENT ON COLUMN public.busi_prescription_task.algorithm_run_id IS '当前/最近算法 run_id → busi_analysis_run.run_id';
COMMENT ON COLUMN public.busi_prescription_task.algorithm_task_id IS '算法进度任务键（UUID 等）；消息化后可仅作辅助';
COMMENT ON COLUMN public.busi_prescription_task.algorithm_report_id IS '算法报告/产物组 ID（兼容旧字段）';
COMMENT ON COLUMN public.busi_prescription_task.execution_mode IS 'quantitative|qualitative（主要卫星）';
COMMENT ON COLUMN public.busi_prescription_task.result_summary IS '结果摘要 JSON（业务侧展示用）';
COMMENT ON COLUMN public.busi_prescription_task.result_json IS '完整结果 JSON（可选；大体积时可只保留 summary+manifest）';
COMMENT ON COLUMN public.busi_prescription_task.artifact_manifest IS '产物清单 JSON（下载路径/WMS/瓦片等）';
COMMENT ON COLUMN public.busi_prescription_task.error_message IS '失败原因';
COMMENT ON COLUMN public.busi_prescription_task.progress IS '进度 0-100';
COMMENT ON COLUMN public.busi_prescription_task.progress_message IS '进度文案';
COMMENT ON COLUMN public.busi_prescription_task.zip_package IS '原 artifact_package：按类型的 ZIP 等对象状态 JSONB';
COMMENT ON COLUMN public.busi_prescription_task.archive_manifest IS '原 archive_task：按 archive_type 的归档状态 JSONB';
COMMENT ON COLUMN public.busi_prescription_task.cog_transfer IS '原 cog_transfer_task：输入影像 COG 转换状态 JSONB';
COMMENT ON COLUMN public.busi_prescription_task.analyze_start_time IS '处方生成开始时间';
COMMENT ON COLUMN public.busi_prescription_task.analyze_end_time IS '处方生成结束时间';
COMMENT ON COLUMN public.busi_prescription_task.create_time IS '创建时间';
COMMENT ON COLUMN public.busi_prescription_task.update_time IS '更新时间';
COMMENT ON COLUMN public.busi_prescription_task.create_by IS '创建人';
COMMENT ON COLUMN public.busi_prescription_task.update_by IS '更新人';
COMMENT ON COLUMN public.busi_prescription_task.remark IS '备注';

CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_status
    ON public.busi_prescription_task (status);
CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_mode
    ON public.busi_prescription_task (algorithm_mode);
CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_create_time
    ON public.busi_prescription_task (create_time DESC);
CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_run_id
    ON public.busi_prescription_task (algorithm_run_id);

-- ---------------------------------------------------------------------------
-- 2) 任务关联田块（一对多，保留独立表）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_prescription_task_field
(
    id          bigint       NOT NULL,
    task_id     bigint       NOT NULL,
    field_id    bigint       NOT NULL,
    field_name  varchar(255) DEFAULT '',
    field_code  varchar(255) DEFAULT '',
    crop_type   varchar(512) DEFAULT '',
    area        numeric      NOT NULL DEFAULT 0,
    sort        int          NOT NULL DEFAULT 0,
    create_time timestamp(6),
    update_time timestamp(6),
    create_by   varchar(255),
    update_by   varchar(255),
    remark      varchar(512),

    CONSTRAINT busi_prescription_task_field_pkey PRIMARY KEY (id),
    CONSTRAINT uk_busi_prescription_task_field UNIQUE (task_id, field_id)
);

COMMENT ON TABLE public.busi_prescription_task_field IS '【合并命名】处方任务关联田块快照；对应旧 tb_prescription_task_field';
COMMENT ON COLUMN public.busi_prescription_task_field.id IS '主键（雪花）';
COMMENT ON COLUMN public.busi_prescription_task_field.task_id IS '→ busi_prescription_task.id';
COMMENT ON COLUMN public.busi_prescription_task_field.field_id IS '田块 ID（业务田块表）';
COMMENT ON COLUMN public.busi_prescription_task_field.field_name IS '田块名称快照';
COMMENT ON COLUMN public.busi_prescription_task_field.field_code IS '田块编码快照';
COMMENT ON COLUMN public.busi_prescription_task_field.crop_type IS '作物类型快照';
COMMENT ON COLUMN public.busi_prescription_task_field.area IS '面积快照（平方米）';
COMMENT ON COLUMN public.busi_prescription_task_field.sort IS '排序';
COMMENT ON COLUMN public.busi_prescription_task_field.create_time IS '创建时间';
COMMENT ON COLUMN public.busi_prescription_task_field.update_time IS '更新时间';
COMMENT ON COLUMN public.busi_prescription_task_field.create_by IS '创建人';
COMMENT ON COLUMN public.busi_prescription_task_field.update_by IS '更新人';
COMMENT ON COLUMN public.busi_prescription_task_field.remark IS '备注';

CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_field_task_id
    ON public.busi_prescription_task_field (task_id);
CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_field_field_id
    ON public.busi_prescription_task_field (field_id);

-- ---------------------------------------------------------------------------
-- 3) 任务上传文件（一对多，保留独立表）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_prescription_task_file
(
    id            bigint        NOT NULL,
    task_id       bigint        NOT NULL,
    file_role     varchar(32)   NOT NULL,
    -- image | image_r | image_g | image_b | image_re | image_nir | boundary | …
    original_name varchar(512)  NOT NULL DEFAULT '',
    storage_path  varchar(1024) NOT NULL DEFAULT '',
    file_size     bigint        DEFAULT 0,
    mime_type     varchar(128)  DEFAULT '',
    create_time   timestamp(6),
    update_time   timestamp(6),
    create_by     varchar(255),
    update_by     varchar(255),
    remark        varchar(512),

    CONSTRAINT busi_prescription_task_file_pkey PRIMARY KEY (id)
);

COMMENT ON TABLE public.busi_prescription_task_file IS '【合并命名】处方任务上传影像/边界文件索引；对应旧 tb_prescription_task_file';
COMMENT ON COLUMN public.busi_prescription_task_file.id IS '主键（雪花）';
COMMENT ON COLUMN public.busi_prescription_task_file.task_id IS '→ busi_prescription_task.id';
COMMENT ON COLUMN public.busi_prescription_task_file.file_role IS '文件角色：image|image_r/g/b/re/nir|boundary|zip 等';
COMMENT ON COLUMN public.busi_prescription_task_file.original_name IS '原始文件名';
COMMENT ON COLUMN public.busi_prescription_task_file.storage_path IS '存储路径（本地或对象键）';
COMMENT ON COLUMN public.busi_prescription_task_file.file_size IS '字节大小';
COMMENT ON COLUMN public.busi_prescription_task_file.mime_type IS 'MIME 类型';
COMMENT ON COLUMN public.busi_prescription_task_file.create_time IS '创建时间';
COMMENT ON COLUMN public.busi_prescription_task_file.update_time IS '更新时间';
COMMENT ON COLUMN public.busi_prescription_task_file.create_by IS '创建人';
COMMENT ON COLUMN public.busi_prescription_task_file.update_by IS '更新人';
COMMENT ON COLUMN public.busi_prescription_task_file.remark IS '备注';

CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_file_task_id
    ON public.busi_prescription_task_file (task_id);

-- ---------------------------------------------------------------------------
-- 4) 统一算法运行账本（卫星 / RGB / UAV 三套 run + output 合并）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_analysis_run
(
    run_id                     bigint                      NOT NULL,
    algorithm_type             text                        NOT NULL,
    -- satellite | rgb | uav_multispectral
    run_type                   text                        NOT NULL,
    -- 域内细分：如 rgb_async_upload | demo_sync_auto | …
    status                     text                        NOT NULL DEFAULT 'created',
    -- created | running | succeeded | failed | cancelled

    platform_task_id           bigint,
    -- → busi_prescription_task.id（平台处方任务；可空以兼容非平台调用）

    progress_external_task_id  text,
    -- 算法内部进度键（UUID 等）

    task_dir                   text,
    -- 产物目录键：平台任务下为 platform_task_id 字符串；对应 upload/{taskId}/output

    input_snapshot             jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    result_snapshot            jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    candidates                 jsonb                       NOT NULL DEFAULT '[]'::jsonb,
    -- 卫星 STAC 候选等；其它算法可为空数组
    outputs_index              jsonb                       NOT NULL DEFAULT '[]'::jsonb,
    -- 原 *_run_output 行合并为数组，元素含 storage_role/path/mime/size/georeference 等
    error_summary              jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    extras                     jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    -- 兼容旧 session_id、ui_hint、alg_job_id 等零散字段

    caller_system              text                        NOT NULL DEFAULT 'smart-rice',
    created_time               timestamp(6) with time zone NOT NULL DEFAULT now(),
    updated_time               timestamp(6) with time zone NOT NULL DEFAULT now(),
    completed_time             timestamp(6) with time zone,

    CONSTRAINT busi_analysis_run_pkey PRIMARY KEY (run_id),
    CONSTRAINT busi_analysis_run_algorithm_type_check CHECK (
        algorithm_type = ANY (ARRAY['satellite', 'rgb', 'uav_multispectral'])
    ),
    CONSTRAINT busi_analysis_run_status_check CHECK (
        status = ANY (ARRAY['created', 'running', 'succeeded', 'failed', 'cancelled'])
    )
);

COMMENT ON TABLE public.busi_analysis_run IS '【合并表】统一算法运行账本；合并卫星/RGB/UAV 的 analysis_run，并以 outputs_index 吸收 run_output';
COMMENT ON COLUMN public.busi_analysis_run.run_id IS '算法运行主键（雪花）；API 以 string 传递';
COMMENT ON COLUMN public.busi_analysis_run.algorithm_type IS '算法域：satellite|rgb|uav_multispectral';
COMMENT ON COLUMN public.busi_analysis_run.run_type IS '域内运行类型细分（兼容旧 run_type 取值）';
COMMENT ON COLUMN public.busi_analysis_run.status IS 'created|running|succeeded|failed|cancelled';
COMMENT ON COLUMN public.busi_analysis_run.platform_task_id IS '平台处方任务 ID → busi_prescription_task.id';
COMMENT ON COLUMN public.busi_analysis_run.progress_external_task_id IS '算法进度外部 task_id（UUID 等）';
COMMENT ON COLUMN public.busi_analysis_run.task_dir IS '产物目录键；平台任务推荐等于 platform_task_id 字符串（扁平 output/）';
COMMENT ON COLUMN public.busi_analysis_run.input_snapshot IS '输入参数/路径摘要 JSONB';
COMMENT ON COLUMN public.busi_analysis_run.result_snapshot IS '结果摘要 JSONB（统计/图例/下载索引等）';
COMMENT ON COLUMN public.busi_analysis_run.candidates IS '候选影像等 JSONB 数组（主要卫星）';
COMMENT ON COLUMN public.busi_analysis_run.outputs_index IS '产物索引 JSONB 数组（原 run_output 合并）';
COMMENT ON COLUMN public.busi_analysis_run.error_summary IS '失败摘要 JSONB';
COMMENT ON COLUMN public.busi_analysis_run.extras IS '扩展 JSONB（session_id/ui_hint/alg_job_id 等兼容字段）';
COMMENT ON COLUMN public.busi_analysis_run.caller_system IS '调用方系统标识';
COMMENT ON COLUMN public.busi_analysis_run.created_time IS '创建时间';
COMMENT ON COLUMN public.busi_analysis_run.updated_time IS '更新时间';
COMMENT ON COLUMN public.busi_analysis_run.completed_time IS '完成/失败时间';

CREATE INDEX IF NOT EXISTS idx_busi_analysis_run_platform_task
    ON public.busi_analysis_run (platform_task_id);
CREATE INDEX IF NOT EXISTS idx_busi_analysis_run_type_status
    ON public.busi_analysis_run (algorithm_type, status);
CREATE INDEX IF NOT EXISTS idx_busi_analysis_run_progress_task
    ON public.busi_analysis_run (progress_external_task_id);
CREATE INDEX IF NOT EXISTS idx_busi_analysis_run_created
    ON public.busi_analysis_run (created_time DESC);

-- ---------------------------------------------------------------------------
-- 5) 地图发布（三套 map_publish 合并；图层多时保留行表）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_map_publish
(
    publish_id         bigint                      NOT NULL,
    run_id             bigint                      NOT NULL,
    -- → busi_analysis_run.run_id
    layer_kind         text                        NOT NULL DEFAULT 'prescription_map',
    -- prescription_map | prescription_level | nitrogen_requirement | thematic_* | …
    output_role        text,
    -- 对应 outputs_index 中的 storage_role；替代旧 primary_output_id
    geoserver          jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    publish_state      jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    legend_snapshot    jsonb                       NOT NULL DEFAULT '{}'::jsonb,
    is_published       boolean                     NOT NULL DEFAULT false,
    created_time       timestamp(6) with time zone NOT NULL DEFAULT now(),
    updated_time       timestamp(6) with time zone NOT NULL DEFAULT now(),

    CONSTRAINT busi_map_publish_pkey PRIMARY KEY (publish_id)
);

COMMENT ON TABLE public.busi_map_publish IS '【合并表】GeoServer WMS 发布记录；合并卫星/RGB/UAV 的 map_publish';
COMMENT ON COLUMN public.busi_map_publish.publish_id IS '发布主键（雪花）；API 以 string 传递';
COMMENT ON COLUMN public.busi_map_publish.run_id IS '→ busi_analysis_run.run_id';
COMMENT ON COLUMN public.busi_map_publish.layer_kind IS '图层语义：prescription_map 等';
COMMENT ON COLUMN public.busi_map_publish.output_role IS '关联 outputs_index.storage_role；替代旧 primary_output_id';
COMMENT ON COLUMN public.busi_map_publish.geoserver IS 'JSONB：workspace、layer_name、wms_url、GetMap 参数等';
COMMENT ON COLUMN public.busi_map_publish.publish_state IS 'JSONB：status/attempt_count/last_error 等';
COMMENT ON COLUMN public.busi_map_publish.legend_snapshot IS '发布时图例快照 JSONB';
COMMENT ON COLUMN public.busi_map_publish.is_published IS '是否已成功发布可 GetMap';
COMMENT ON COLUMN public.busi_map_publish.created_time IS '创建时间';
COMMENT ON COLUMN public.busi_map_publish.updated_time IS '更新时间';

CREATE INDEX IF NOT EXISTS idx_busi_map_publish_run_id
    ON public.busi_map_publish (run_id);
CREATE INDEX IF NOT EXISTS idx_busi_map_publish_run_layer
    ON public.busi_map_publish (run_id, layer_kind);
CREATE INDEX IF NOT EXISTS idx_busi_map_publish_published
    ON public.busi_map_publish (is_published)
    WHERE is_published = true;

-- ---------------------------------------------------------------------------
-- 6) 删除后异步清理 job（方案 B）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.busi_task_cleanup_job
(
    id               bigint        NOT NULL,
    task_id          bigint        NOT NULL,
    algorithm_mode   varchar(32)   NOT NULL DEFAULT '',
    status           varchar(32)   NOT NULL DEFAULT 'pending',
    attempt          int           NOT NULL DEFAULT 0,
    max_attempt      int           NOT NULL DEFAULT 3,
    snapshot         jsonb         NOT NULL DEFAULT '{}'::jsonb,
    last_error       varchar(1000) DEFAULT '',
    created_time     timestamp     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_time     timestamp     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_time     timestamp     DEFAULT NULL,
    finished_time    timestamp     DEFAULT NULL,
    CONSTRAINT busi_task_cleanup_job_pkey PRIMARY KEY (id),
    CONSTRAINT busi_task_cleanup_job_status_check CHECK (
        status = ANY (ARRAY['pending', 'running', 'succeeded', 'failed'])
    )
);

COMMENT ON TABLE public.busi_task_cleanup_job IS '处方任务删除后异步清理（WMS/MinIO/磁盘）';

CREATE INDEX IF NOT EXISTS idx_busi_task_cleanup_job_status_created
    ON public.busi_task_cleanup_job (status, created_time);
CREATE INDEX IF NOT EXISTS idx_busi_task_cleanup_job_task_id
    ON public.busi_task_cleanup_job (task_id);

-- =============================================================================
-- 过渡说明（注释，非可执行）
-- 1. 旧表勿删：tb_prescription_*、tb_cog_transfer_task、alg_*_analysis_run、alg_*_run_output、alg_*_map_publish
-- 2. 新代码读写 busi_*；稳定后再手工迁数 / 删旧表
-- 3. zip_package / archive_manifest / cog_transfer / outputs_index 的元素结构在应用层约定即可
-- =============================================================================
