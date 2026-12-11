-- =============================================================================
-- rice-algorithms-server / public schema DDL backup
-- Source   : remote PostgreSQL (application.yml -> spring.datasource)
-- Tool     : pg_dump --schema-only（含 COMMENT / INDEX / CONSTRAINT / SEQUENCE）
-- Scope    : 算法服务代码使用的 public.alg_* 业务表（共 9 张）
--
-- Satellite (src/dao/satellite_* + config.deps._SATELLITE_TABLES)
--   alg_analysis_run / alg_run_output / alg_map_publish
-- UAV (src/dao/uav_* + config.deps._UAV_TABLES)
--   alg_uav_analysis_run / alg_uav_run_output / alg_uav_map_publish
-- RGB (src/dao/rgb_analysis_run_dao + model/enums/rgb；远程库齐套)
--   alg_rgb_analysis_run / alg_rgb_run_output / alg_rgb_map_publish
-- =============================================================================

--
-- PostgreSQL database dump
--
-- Dumped from database version 13.14
-- Dumped by pg_dump version 16.9
SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;
SET default_table_access_method = heap;
--
-- Name: alg_analysis_run; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_analysis_run (
    run_id bigint NOT NULL,
    run_type text NOT NULL,
    status text DEFAULT 'created'::text NOT NULL,
    progress_external_task_id text,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    result_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    candidates jsonb DEFAULT '[]'::jsonb NOT NULL,
    outputs_index jsonb DEFAULT '[]'::jsonb NOT NULL,
    session_id text,
    ui_hint jsonb DEFAULT '{}'::jsonb NOT NULL,
    error_summary jsonb DEFAULT '{}'::jsonb NOT NULL,
    alg_job_id uuid,
    caller_system text DEFAULT 'satellite_unified_server'::text NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    updated_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    completed_time timestamp(6) with time zone,
    CONSTRAINT alg_analysis_run_status_check CHECK ((status = ANY (ARRAY['created'::text, 'running'::text, 'succeeded'::text, 'failed'::text, 'cancelled'::text])))
);
--
-- Name: TABLE alg_analysis_run; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_analysis_run IS '一次用户可见的卫星分析（Demo 一键 / 异步 upload / auto rx）；业务语义以 JSONB 为主';
--
-- Name: COLUMN alg_analysis_run.run_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.run_id IS '分析主键（BIGINT 雪花 ID，应用层生成）；API JSON 以 string 返回；路径 /satellite/api/runs/{run_id}';
--
-- Name: COLUMN alg_analysis_run.run_type; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.run_type IS '运行类型：demo_sync_auto | demo_sync_local | async_upload | async_rq';
--
-- Name: COLUMN alg_analysis_run.status; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.status IS '生命周期：created | running | succeeded | failed | cancelled';
--
-- Name: COLUMN alg_analysis_run.progress_external_task_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.progress_external_task_id IS '可选；对齐 progress_manager / progress_state 的 task_id，便于 /api/progress 代理';
--
-- Name: COLUMN alg_analysis_run.input_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.input_snapshot IS 'JSONB：AOI 摘要、date_start/end、云量、DAT、肥料参数、区划、data_source 等输入';
--
-- Name: COLUMN alg_analysis_run.result_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.result_snapshot IS 'JSONB：mode_decision、statistics、download_assets、legend_config、推荐量摘要';
--
-- Name: COLUMN alg_analysis_run.candidates; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.candidates IS 'JSONB 数组：STAC 候选影像 Top N（scene_id、score、label、recommendation）';
--
-- Name: COLUMN alg_analysis_run.outputs_index; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.outputs_index IS 'JSONB 数组：下载/渲染 URL 索引，列表 API 可少 JOIN alg_run_output';
--
-- Name: COLUMN alg_analysis_run.session_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.session_id IS '浏览器会话 id；用于同页多次分析与刷新恢复';
--
-- Name: COLUMN alg_analysis_run.ui_hint; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.ui_hint IS 'JSONB：轻量 UI 状态（如 selected_scene_id、结果抽屉开关）';
--
-- Name: COLUMN alg_analysis_run.error_summary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.error_summary IS 'JSONB：失败时 code、message、stage 等摘要';
--
-- Name: COLUMN alg_analysis_run.alg_job_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.alg_job_id IS '可选；关联 alg.algorithm_jobs.job_id（UUID，不修改 alg 表结构；实施时再加 FK）';
--
-- Name: COLUMN alg_analysis_run.caller_system; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.caller_system IS '调用方系统标识，默认 satellite_unified_server';
--
-- Name: COLUMN alg_analysis_run.created_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.created_time IS '记录创建时间';
--
-- Name: COLUMN alg_analysis_run.updated_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.updated_time IS '最后更新时间';
--
-- Name: COLUMN alg_analysis_run.completed_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_analysis_run.completed_time IS '分析完成或失败时间；status 为 succeeded/failed 时写入';
--
-- Name: alg_map_publish; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_map_publish (
    publish_id bigint NOT NULL,
    run_id bigint NOT NULL,
    primary_output_id bigint NOT NULL,
    geoserver jsonb DEFAULT '{}'::jsonb NOT NULL,
    publish_state jsonb DEFAULT '{}'::jsonb NOT NULL,
    is_published boolean DEFAULT false NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    updated_time timestamp(6) with time zone DEFAULT now() NOT NULL
);
--
-- Name: TABLE alg_map_publish; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_map_publish IS 'GeoServer WMS 发布记录；主处方 GeoTIFF 发布为 WMS 图层（参考 FVC tb_service_instance）';
--
-- Name: COLUMN alg_map_publish.publish_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.publish_id IS '发布记录主键（BIGINT 雪花 ID，应用层生成；API JSON 以 string 返回）';
--
-- Name: COLUMN alg_map_publish.run_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.run_id IS '所属分析 run_id（→ public.alg_analysis_run；API JSON 以 string 返回）';
--
-- Name: COLUMN alg_map_publish.primary_output_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.primary_output_id IS '作为 WMS 数据源的主处方 alg_run_output（通常为 prescription_map GeoTIFF；API JSON 以 string 返回）';
--
-- Name: COLUMN alg_map_publish.geoserver; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.geoserver IS 'JSONB：workspace、layer_name、wms_url、GetMap other_params';
--
-- Name: COLUMN alg_map_publish.publish_state; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.publish_state IS 'JSONB：status pending|running|succeeded|failed、attempt_count、last_error、rest_trace';
--
-- Name: COLUMN alg_map_publish.is_published; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.is_published IS '是否已成功发布并可 GetMap';
--
-- Name: COLUMN alg_map_publish.created_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.created_time IS '发布记录创建时间';
--
-- Name: COLUMN alg_map_publish.updated_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_map_publish.updated_time IS '发布状态最后更新时间';
--
-- Name: alg_rgb_analysis_run; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_rgb_analysis_run (
    run_id bigint NOT NULL,
    run_type text NOT NULL,
    status text DEFAULT 'created'::text NOT NULL,
    progress_external_task_id text,
    task_dir text,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    result_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    outputs_index jsonb DEFAULT '[]'::jsonb NOT NULL,
    session_id text,
    ui_hint jsonb DEFAULT '{}'::jsonb NOT NULL,
    error_summary jsonb DEFAULT '{}'::jsonb NOT NULL,
    alg_job_id uuid,
    caller_system text DEFAULT 'rgb_unified_server'::text NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    updated_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    completed_time timestamp(6) with time zone,
    CONSTRAINT alg_rgb_analysis_run_status_check CHECK ((status = ANY (ARRAY['created'::text, 'running'::text, 'succeeded'::text, 'failed'::text, 'cancelled'::text])))
);
--
-- Name: TABLE alg_rgb_analysis_run; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_rgb_analysis_run IS 'RGB 处方分析主记录（异步 upload / 多波段 / 专题图）；业务语义以 JSONB 为主';
--
-- Name: COLUMN alg_rgb_analysis_run.run_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.run_id IS '分析主键（BIGINT 雪花 ID，应用层生成）；API JSON 以 string 返回；路径 /rgb/api/runs/{run_id}';
--
-- Name: COLUMN alg_rgb_analysis_run.run_type; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.run_type IS '运行类型：rgb_async_upload | rgb_multifile | rgb_thematic';
--
-- Name: COLUMN alg_rgb_analysis_run.status; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.status IS '生命周期：created | running | succeeded | failed | cancelled';
--
-- Name: COLUMN alg_rgb_analysis_run.progress_external_task_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.progress_external_task_id IS '对齐 progress_manager 的 task_id（UUID hex）；便于 /rgb/api/progress/{task_id} 关联';
--
-- Name: COLUMN alg_rgb_analysis_run.task_dir; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.task_dir IS '输出目录名，如 nyygfx_20260614203124_rgb；对应 resources/rgb_fertilizer/output/{task_dir}';
--
-- Name: COLUMN alg_rgb_analysis_run.input_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.input_snapshot IS 'JSONB：Ns、DAT、x_mode、fertilizer_type、levels、影像路径摘要、边界模式等输入';
--
-- Name: COLUMN alg_rgb_analysis_run.result_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.result_snapshot IS 'JSONB：stats 摘要、legend_config、fertilizer_plan、bounds、download 索引、WMS 图例参数';
--
-- Name: COLUMN alg_rgb_analysis_run.outputs_index; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.outputs_index IS 'JSONB 数组：下载/渲染 URL 索引（zip_bundles、overlay、preview）；列表 API 可少 JOIN output 表';
--
-- Name: COLUMN alg_rgb_analysis_run.session_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.session_id IS '浏览器会话 id；Demo 页多次分析恢复';
--
-- Name: COLUMN alg_rgb_analysis_run.ui_hint; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.ui_hint IS 'JSONB：轻量 UI 状态（地图 bounds、选中图层等）';
--
-- Name: COLUMN alg_rgb_analysis_run.error_summary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.error_summary IS 'JSONB：失败时 code、message、stage 等摘要';
--
-- Name: COLUMN alg_rgb_analysis_run.alg_job_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.alg_job_id IS '可选；关联 alg.algorithm_jobs.job_id（UUID；不修改 alg 表结构；实施时再加 FK）';
--
-- Name: COLUMN alg_rgb_analysis_run.caller_system; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_analysis_run.caller_system IS '调用方系统标识，默认 rgb_unified_server';
--
-- Name: alg_rgb_map_publish; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_rgb_map_publish (
    publish_id bigint NOT NULL,
    run_id bigint NOT NULL,
    primary_output_id bigint NOT NULL,
    layer_kind text DEFAULT 'prescription_map'::text NOT NULL,
    geoserver jsonb DEFAULT '{}'::jsonb NOT NULL,
    publish_state jsonb DEFAULT '{}'::jsonb NOT NULL,
    legend_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    is_published boolean DEFAULT false NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    updated_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chk_alg_rgb_map_publish_layer_kind CHECK ((layer_kind = ANY (ARRAY['prescription_map'::text, 'prescription_level'::text, 'nitrogen_requirement'::text, 'thematic_agb'::text, 'thematic_pnc'::text, 'thematic_nni'::text, 'thematic_cluster'::text])))
);
--
-- Name: TABLE alg_rgb_map_publish; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_rgb_map_publish IS 'RGB GeoTIFF → GeoServer WMS 发布记录；参考 satellite public.alg_map_publish';
--
-- Name: COLUMN alg_rgb_map_publish.primary_output_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_map_publish.primary_output_id IS 'WMS 数据源 alg_rgb_run_output.output_id（通常为 prescription_map GeoTIFF）';
--
-- Name: COLUMN alg_rgb_map_publish.layer_kind; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_map_publish.layer_kind IS '发布图层语义；P0 自动发布 prescription_map（fertilizer_rgb.tif）';
--
-- Name: COLUMN alg_rgb_map_publish.geoserver; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_map_publish.geoserver IS 'JSONB：workspace、layer_name、wms_url、GetMap other_params';
--
-- Name: COLUMN alg_rgb_map_publish.publish_state; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_map_publish.publish_state IS 'JSONB：status pending|running|succeeded|failed、attempt_count、last_error';
--
-- Name: COLUMN alg_rgb_map_publish.legend_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_map_publish.legend_snapshot IS 'JSONB：发布时使用的 LegendStyleSpec 快照（kind、zones、thresholds）';
--
-- Name: alg_rgb_run_output; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_rgb_run_output (
    output_id bigint NOT NULL,
    run_id bigint NOT NULL,
    storage_role text NOT NULL,
    file_path_abs text NOT NULL,
    file_path_rel text,
    cog_path_abs text,
    mime_type text DEFAULT 'image/tiff'::text,
    size_bytes bigint,
    checksum_sha256 text,
    is_primary boolean DEFAULT false NOT NULL,
    wms_eligible boolean DEFAULT false NOT NULL,
    georeference jsonb DEFAULT '{}'::jsonb NOT NULL,
    file_meta jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chk_alg_rgb_run_output_storage_role CHECK ((storage_role = ANY (ARRAY['prescription_map'::text, 'prescription_level'::text, 'nitrogen_requirement'::text, 'thematic_agb'::text, 'thematic_pnc'::text, 'thematic_nni'::text, 'thematic_cluster'::text, 'prescription_preview'::text, 'thematic_figure'::text, 'report_pdf'::text, 'zip_bundle'::text, 'metadata_json'::text, 'other'::text])))
);
--
-- Name: TABLE alg_rgb_run_output; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_rgb_run_output IS 'RGB 分析产物行；大文件在磁盘，库中仅存路径与 JSONB 元数据';
--
-- Name: COLUMN alg_rgb_run_output.storage_role; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.storage_role IS '产物角色：prescription_map（主处方 TIF）| prescription_level | nitrogen_requirement | thematic_* | prescription_preview | report_pdf | zip_bundle';
--
-- Name: COLUMN alg_rgb_run_output.file_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.file_path_abs IS '服务器绝对路径；须在 src/resources/rgb_fertilizer/output 允许根目录内';
--
-- Name: COLUMN alg_rgb_run_output.file_path_rel; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.file_path_rel IS '相对 resources/rgb_fertilizer 的路径；供 /rgb/resources/output/{task_dir}/...';
--
-- Name: COLUMN alg_rgb_run_output.cog_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.cog_path_abs IS '可选 COG 路径；与 prescription_map 相同时可等于 file_path_abs';
--
-- Name: COLUMN alg_rgb_run_output.is_primary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.is_primary IS '是否该 run 的主处方栅格（通常唯一 prescription_map=true）';
--
-- Name: COLUMN alg_rgb_run_output.wms_eligible; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.wms_eligible IS '是否允许作为 GeoServer WMS 数据源（P0 仅 prescription_map=true）';
--
-- Name: COLUMN alg_rgb_run_output.georeference; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.georeference IS 'JSONB：epsg、bbox_wgs84（与 metadata.stats.bounds 一致）、width、height、transform 摘要';
--
-- Name: COLUMN alg_rgb_run_output.file_meta; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_rgb_run_output.file_meta IS 'JSONB：dtype、nodata、level_rates、prescription_unique_values、source_filename 等';
--
-- Name: alg_run_output; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_run_output (
    output_id bigint NOT NULL,
    run_id bigint NOT NULL,
    storage_role text NOT NULL,
    file_path_abs text NOT NULL,
    file_path_rel text,
    cog_path_abs text,
    mime_type text DEFAULT 'image/tiff'::text,
    size_bytes bigint,
    checksum_sha256 text,
    is_primary boolean DEFAULT false NOT NULL,
    georeference jsonb DEFAULT '{}'::jsonb NOT NULL,
    file_meta jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_time timestamp(6) with time zone DEFAULT now() NOT NULL
);
--
-- Name: TABLE alg_run_output; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_run_output IS '单次分析产生的处方/预览/ZIP/COG 等文件实体；路径在磁盘，库中仅存元数据';
--
-- Name: COLUMN alg_run_output.output_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.output_id IS '产物行主键（BIGINT 雪花 ID，应用层生成；API JSON 以 string 返回）';
--
-- Name: COLUMN alg_run_output.run_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.run_id IS '所属分析 run_id（→ public.alg_analysis_run；API JSON 以 string 返回）';
--
-- Name: COLUMN alg_run_output.storage_role; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.storage_role IS '产物角色：prescription_map | prescription_preview | thematic_figure | cog_render | zip_bundle';
--
-- Name: COLUMN alg_run_output.file_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.file_path_abs IS '服务器绝对路径；须在 OUTPUT_BASE / resources 允许根目录内';
--
-- Name: COLUMN alg_run_output.file_path_rel; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.file_path_rel IS '相对输出根路径；供 /satellite/download/{rel_path}';
--
-- Name: COLUMN alg_run_output.cog_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.cog_path_abs IS 'COG 绝对路径；供 /api/rx-render-tiles 瓦片渲染';
--
-- Name: COLUMN alg_run_output.mime_type; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.mime_type IS 'MIME 类型，默认 image/tiff';
--
-- Name: COLUMN alg_run_output.size_bytes; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.size_bytes IS '文件大小（字节）；API JSON 建议以 string 返回（同雪花 ID 精度策略）';
--
-- Name: COLUMN alg_run_output.checksum_sha256; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.checksum_sha256 IS 'SHA256 校验；可选，用于发布与下载校验';
--
-- Name: COLUMN alg_run_output.is_primary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.is_primary IS '是否该 run 的主处方栅格（通常唯一 prescription_map=true）';
--
-- Name: COLUMN alg_run_output.georeference; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.georeference IS 'JSONB：epsg、bbox_wgs84、width、height、transform 摘要';
--
-- Name: COLUMN alg_run_output.file_meta; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.file_meta IS 'JSONB：band_count、compression、source_scene_id、rx 模式等扩展';
--
-- Name: COLUMN alg_run_output.created_time; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_run_output.created_time IS '产物登记时间';
--
-- Name: alg_uav_analysis_run; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_uav_analysis_run (
    run_id bigint NOT NULL,
    run_type text NOT NULL,
    status text DEFAULT 'created'::text NOT NULL,
    progress_external_task_id text,
    task_dir text,
    input_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    result_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    outputs_index jsonb DEFAULT '[]'::jsonb NOT NULL,
    session_id text,
    ui_hint jsonb DEFAULT '{}'::jsonb NOT NULL,
    error_summary jsonb DEFAULT '{}'::jsonb NOT NULL,
    alg_job_id uuid,
    caller_system text DEFAULT 'uav_unified_server'::text NOT NULL,
    created_time timestamp with time zone DEFAULT now() NOT NULL,
    updated_time timestamp with time zone DEFAULT now() NOT NULL,
    completed_time timestamp with time zone
);
--
-- Name: TABLE alg_uav_analysis_run; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_uav_analysis_run IS 'UAV 多光谱处方分析主记录（异步 upload / 散装单波段 / 路径模式）；业务语义以 JSONB 为主';
--
-- Name: COLUMN alg_uav_analysis_run.run_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.run_id IS '分析主键（BIGINT 雪花 ID，应用层生成）；API JSON 以 string 返回；路径 /uav/api/runs/{run_id}';
--
-- Name: COLUMN alg_uav_analysis_run.run_type; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.run_type IS '运行类型（应用层校验）：uav_async_upload | uav_multifile | uav_path';
--
-- Name: COLUMN alg_uav_analysis_run.status; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.status IS '生命周期（应用层校验）：created | running | succeeded | failed | cancelled';
--
-- Name: COLUMN alg_uav_analysis_run.progress_external_task_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.progress_external_task_id IS '对齐 progress_manager 的 task_id（UUID hex）；便于 /uav/api/progress/{task_id} 关联';
--
-- Name: COLUMN alg_uav_analysis_run.task_dir; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.task_dir IS '输出目录名，如 20260615_115641_0666bbaa；对应 resources/uav_multispectral_fertilizer/outputs/{task_dir}';
--
-- Name: COLUMN alg_uav_analysis_run.input_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.input_snapshot IS 'JSONB：Ns、DAT、fertilizer_type、levels、band_order（R,G,B,RE,NIR）、影像路径摘要、边界模式等输入';
--
-- Name: COLUMN alg_uav_analysis_run.result_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.result_snapshot IS 'JSONB：stats 摘要、legend_config、fertilizer_plan、bounds、download 索引、WMS 图例参数';
--
-- Name: COLUMN alg_uav_analysis_run.outputs_index; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.outputs_index IS 'JSONB 数组：下载/渲染 URL 索引（zip_bundles、overlay、preview）；列表 API 可少 JOIN output 表';
--
-- Name: COLUMN alg_uav_analysis_run.session_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.session_id IS '浏览器会话 id；Demo 页多次分析恢复';
--
-- Name: COLUMN alg_uav_analysis_run.ui_hint; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.ui_hint IS 'JSONB：轻量 UI 状态（地图 bounds、选中图层等）';
--
-- Name: COLUMN alg_uav_analysis_run.error_summary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.error_summary IS 'JSONB：失败时 code、message、stage 等摘要';
--
-- Name: COLUMN alg_uav_analysis_run.alg_job_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.alg_job_id IS '可选；关联 alg.algorithm_jobs.job_id（UUID；不修改 alg 表结构；实施时再加 FK）';
--
-- Name: COLUMN alg_uav_analysis_run.caller_system; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_analysis_run.caller_system IS '调用方系统标识，默认 uav_unified_server';
--
-- Name: alg_uav_map_publish; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_uav_map_publish (
    publish_id bigint NOT NULL,
    run_id bigint NOT NULL,
    primary_output_id bigint NOT NULL,
    layer_kind text DEFAULT 'prescription_map'::text NOT NULL,
    geoserver jsonb DEFAULT '{}'::jsonb NOT NULL,
    publish_state jsonb DEFAULT '{}'::jsonb NOT NULL,
    legend_snapshot jsonb DEFAULT '{}'::jsonb NOT NULL,
    is_published boolean DEFAULT false NOT NULL,
    created_time timestamp with time zone DEFAULT now() NOT NULL,
    updated_time timestamp with time zone DEFAULT now() NOT NULL
);
--
-- Name: TABLE alg_uav_map_publish; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_uav_map_publish IS 'UAV GeoTIFF → GeoServer WMS 发布记录；参考 rgb public.alg_rgb_map_publish';
--
-- Name: COLUMN alg_uav_map_publish.primary_output_id; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_map_publish.primary_output_id IS 'WMS 数据源 alg_uav_run_output.output_id（通常为 prescription_map GeoTIFF）';
--
-- Name: COLUMN alg_uav_map_publish.layer_kind; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_map_publish.layer_kind IS '发布图层语义（应用层校验）：prescription_map | prescription_level | nitrogen_requirement | thematic_*；P0 自动发布 prescription_map';
--
-- Name: COLUMN alg_uav_map_publish.geoserver; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_map_publish.geoserver IS 'JSONB：workspace、layer_name、wms_url、GetMap other_params';
--
-- Name: COLUMN alg_uav_map_publish.publish_state; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_map_publish.publish_state IS 'JSONB：status pending|running|succeeded|failed、attempt_count、last_error';
--
-- Name: COLUMN alg_uav_map_publish.legend_snapshot; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_map_publish.legend_snapshot IS 'JSONB：发布时使用的 LegendStyleSpec 快照（kind、zones、thresholds；dose_threshold ← level_rates）';
--
-- Name: alg_uav_run_output; Type: TABLE; Schema: public; Owner: -
--
CREATE TABLE public.alg_uav_run_output (
    output_id bigint NOT NULL,
    run_id bigint NOT NULL,
    storage_role text NOT NULL,
    file_path_abs text NOT NULL,
    file_path_rel text,
    cog_path_abs text,
    mime_type text DEFAULT 'image/tiff'::text,
    size_bytes bigint,
    checksum_sha256 text,
    is_primary boolean DEFAULT false NOT NULL,
    wms_eligible boolean DEFAULT false NOT NULL,
    georeference jsonb DEFAULT '{}'::jsonb NOT NULL,
    file_meta jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_time timestamp with time zone DEFAULT now() NOT NULL
);
--
-- Name: TABLE alg_uav_run_output; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON TABLE public.alg_uav_run_output IS 'UAV 分析产物行；大文件在磁盘，库中仅存路径与 JSONB 元数据';
--
-- Name: COLUMN alg_uav_run_output.storage_role; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.storage_role IS '产物角色（应用层校验，见映射表 §10）：prescription_map | prescription_level | nitrogen_requirement | thematic_* | prescription_preview | report_pdf | zip_bundle | metadata_json | other';
--
-- Name: COLUMN alg_uav_run_output.file_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.file_path_abs IS '服务器绝对路径；须在 src/resources/uav_multispectral_fertilizer/outputs 允许根目录内';
--
-- Name: COLUMN alg_uav_run_output.file_path_rel; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.file_path_rel IS '相对 resources/uav_multispectral_fertilizer 的路径；供 /uav/_out/{task_dir}/...';
--
-- Name: COLUMN alg_uav_run_output.cog_path_abs; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.cog_path_abs IS '可选 COG 路径；与 prescription_map 相同时可等于 file_path_abs';
--
-- Name: COLUMN alg_uav_run_output.is_primary; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.is_primary IS '是否该 run 的主处方栅格（通常唯一 prescription_map=true，对应 rice_prescription_ms.tif）';
--
-- Name: COLUMN alg_uav_run_output.wms_eligible; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.wms_eligible IS '是否允许作为 GeoServer WMS 数据源（P0 仅 prescription_map=true）';
--
-- Name: COLUMN alg_uav_run_output.georeference; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.georeference IS 'JSONB：epsg、bbox_wgs84（与 metadata.stats.bounds 一致）、width、height、transform 摘要';
--
-- Name: COLUMN alg_uav_run_output.file_meta; Type: COMMENT; Schema: public; Owner: -
--
COMMENT ON COLUMN public.alg_uav_run_output.file_meta IS 'JSONB：dtype、nodata、level_rates、prescription_unique_values、source_filename、logical_name（如 rice_fertilizer_prescription_tif）等';
--
-- Name: alg_analysis_run alg_analysis_run_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_analysis_run
    ADD CONSTRAINT alg_analysis_run_pkey PRIMARY KEY (run_id);
--
-- Name: alg_map_publish alg_map_publish_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_map_publish
    ADD CONSTRAINT alg_map_publish_pkey PRIMARY KEY (publish_id);
--
-- Name: alg_rgb_analysis_run alg_rgb_analysis_run_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_analysis_run
    ADD CONSTRAINT alg_rgb_analysis_run_pkey PRIMARY KEY (run_id);
--
-- Name: alg_rgb_map_publish alg_rgb_map_publish_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_map_publish
    ADD CONSTRAINT alg_rgb_map_publish_pkey PRIMARY KEY (publish_id);
--
-- Name: alg_rgb_run_output alg_rgb_run_output_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_run_output
    ADD CONSTRAINT alg_rgb_run_output_pkey PRIMARY KEY (output_id);
--
-- Name: alg_run_output alg_run_output_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_run_output
    ADD CONSTRAINT alg_run_output_pkey PRIMARY KEY (output_id);
--
-- Name: alg_uav_analysis_run alg_uav_analysis_run_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_analysis_run
    ADD CONSTRAINT alg_uav_analysis_run_pkey PRIMARY KEY (run_id);
--
-- Name: alg_uav_map_publish alg_uav_map_publish_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_map_publish
    ADD CONSTRAINT alg_uav_map_publish_pkey PRIMARY KEY (publish_id);
--
-- Name: alg_uav_run_output alg_uav_run_output_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_run_output
    ADD CONSTRAINT alg_uav_run_output_pkey PRIMARY KEY (output_id);
--
-- Name: idx_alg_analysis_run_candidates_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_candidates_gin ON public.alg_analysis_run USING gin (candidates jsonb_path_ops);
--
-- Name: idx_alg_analysis_run_input_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_input_gin ON public.alg_analysis_run USING gin (input_snapshot);
--
-- Name: idx_alg_analysis_run_progress_task; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_progress_task ON public.alg_analysis_run USING btree (progress_external_task_id) WHERE (progress_external_task_id IS NOT NULL);
--
-- Name: idx_alg_analysis_run_result_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_result_gin ON public.alg_analysis_run USING gin (result_snapshot);
--
-- Name: idx_alg_analysis_run_session; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_session ON public.alg_analysis_run USING btree (session_id, created_time DESC) WHERE (session_id IS NOT NULL);
--
-- Name: idx_alg_analysis_run_status_created_time; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_analysis_run_status_created_time ON public.alg_analysis_run USING btree (status, created_time DESC);
--
-- Name: idx_alg_map_publish_published; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_map_publish_published ON public.alg_map_publish USING btree (is_published, updated_time DESC) WHERE (is_published = true);
--
-- Name: idx_alg_map_publish_run_primary; Type: INDEX; Schema: public; Owner: -
--
CREATE UNIQUE INDEX idx_alg_map_publish_run_primary ON public.alg_map_publish USING btree (run_id, primary_output_id);
--
-- Name: idx_alg_rgb_analysis_run_input_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_input_gin ON public.alg_rgb_analysis_run USING gin (input_snapshot);
--
-- Name: idx_alg_rgb_analysis_run_progress_task; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_progress_task ON public.alg_rgb_analysis_run USING btree (progress_external_task_id) WHERE (progress_external_task_id IS NOT NULL);
--
-- Name: idx_alg_rgb_analysis_run_result_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_result_gin ON public.alg_rgb_analysis_run USING gin (result_snapshot);
--
-- Name: idx_alg_rgb_analysis_run_session; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_session ON public.alg_rgb_analysis_run USING btree (session_id, created_time DESC) WHERE (session_id IS NOT NULL);
--
-- Name: idx_alg_rgb_analysis_run_status_created_time; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_status_created_time ON public.alg_rgb_analysis_run USING btree (status, created_time DESC);
--
-- Name: idx_alg_rgb_analysis_run_task_dir; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_analysis_run_task_dir ON public.alg_rgb_analysis_run USING btree (task_dir) WHERE (task_dir IS NOT NULL);
--
-- Name: idx_alg_rgb_map_publish_layer_kind; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_map_publish_layer_kind ON public.alg_rgb_map_publish USING btree (run_id, layer_kind);
--
-- Name: idx_alg_rgb_map_publish_published; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_map_publish_published ON public.alg_rgb_map_publish USING btree (is_published, updated_time DESC) WHERE (is_published = true);
--
-- Name: idx_alg_rgb_map_publish_run_output; Type: INDEX; Schema: public; Owner: -
--
CREATE UNIQUE INDEX idx_alg_rgb_map_publish_run_output ON public.alg_rgb_map_publish USING btree (run_id, primary_output_id);
--
-- Name: idx_alg_rgb_run_output_primary; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_run_output_primary ON public.alg_rgb_run_output USING btree (run_id, is_primary) WHERE (is_primary = true);
--
-- Name: idx_alg_rgb_run_output_role; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_run_output_role ON public.alg_rgb_run_output USING btree (run_id, storage_role);
--
-- Name: idx_alg_rgb_run_output_run_id; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_run_output_run_id ON public.alg_rgb_run_output USING btree (run_id);
--
-- Name: idx_alg_rgb_run_output_wms; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_rgb_run_output_wms ON public.alg_rgb_run_output USING btree (run_id, wms_eligible) WHERE (wms_eligible = true);
--
-- Name: idx_alg_run_output_primary; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_run_output_primary ON public.alg_run_output USING btree (run_id, is_primary) WHERE (is_primary = true);
--
-- Name: idx_alg_run_output_role; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_run_output_role ON public.alg_run_output USING btree (run_id, storage_role);
--
-- Name: idx_alg_run_output_run_id; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_run_output_run_id ON public.alg_run_output USING btree (run_id);
--
-- Name: idx_alg_uav_analysis_run_input_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_input_gin ON public.alg_uav_analysis_run USING gin (input_snapshot);
--
-- Name: idx_alg_uav_analysis_run_progress_task; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_progress_task ON public.alg_uav_analysis_run USING btree (progress_external_task_id) WHERE (progress_external_task_id IS NOT NULL);
--
-- Name: idx_alg_uav_analysis_run_result_gin; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_result_gin ON public.alg_uav_analysis_run USING gin (result_snapshot);
--
-- Name: idx_alg_uav_analysis_run_session; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_session ON public.alg_uav_analysis_run USING btree (session_id, created_time DESC) WHERE (session_id IS NOT NULL);
--
-- Name: idx_alg_uav_analysis_run_status_created_time; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_status_created_time ON public.alg_uav_analysis_run USING btree (status, created_time DESC);
--
-- Name: idx_alg_uav_analysis_run_task_dir; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_analysis_run_task_dir ON public.alg_uav_analysis_run USING btree (task_dir) WHERE (task_dir IS NOT NULL);
--
-- Name: idx_alg_uav_map_publish_layer_kind; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_map_publish_layer_kind ON public.alg_uav_map_publish USING btree (run_id, layer_kind);
--
-- Name: idx_alg_uav_map_publish_published; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_map_publish_published ON public.alg_uav_map_publish USING btree (is_published, updated_time DESC) WHERE (is_published = true);
--
-- Name: idx_alg_uav_map_publish_run_output; Type: INDEX; Schema: public; Owner: -
--
CREATE UNIQUE INDEX idx_alg_uav_map_publish_run_output ON public.alg_uav_map_publish USING btree (run_id, primary_output_id);
--
-- Name: idx_alg_uav_run_output_primary; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_run_output_primary ON public.alg_uav_run_output USING btree (run_id, is_primary) WHERE (is_primary = true);
--
-- Name: idx_alg_uav_run_output_role; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_run_output_role ON public.alg_uav_run_output USING btree (run_id, storage_role);
--
-- Name: idx_alg_uav_run_output_run_id; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_run_output_run_id ON public.alg_uav_run_output USING btree (run_id);
--
-- Name: idx_alg_uav_run_output_wms; Type: INDEX; Schema: public; Owner: -
--
CREATE INDEX idx_alg_uav_run_output_wms ON public.alg_uav_run_output USING btree (run_id, wms_eligible) WHERE (wms_eligible = true);
--
-- Name: alg_map_publish alg_map_publish_primary_output_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_map_publish
    ADD CONSTRAINT alg_map_publish_primary_output_id_fkey FOREIGN KEY (primary_output_id) REFERENCES public.alg_run_output(output_id) ON DELETE RESTRICT;
--
-- Name: alg_map_publish alg_map_publish_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_map_publish
    ADD CONSTRAINT alg_map_publish_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_analysis_run(run_id) ON DELETE CASCADE;
--
-- Name: alg_rgb_map_publish alg_rgb_map_publish_primary_output_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_map_publish
    ADD CONSTRAINT alg_rgb_map_publish_primary_output_id_fkey FOREIGN KEY (primary_output_id) REFERENCES public.alg_rgb_run_output(output_id) ON DELETE RESTRICT;
--
-- Name: alg_rgb_map_publish alg_rgb_map_publish_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_map_publish
    ADD CONSTRAINT alg_rgb_map_publish_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_rgb_analysis_run(run_id) ON DELETE CASCADE;
--
-- Name: alg_rgb_run_output alg_rgb_run_output_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_rgb_run_output
    ADD CONSTRAINT alg_rgb_run_output_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_rgb_analysis_run(run_id) ON DELETE CASCADE;
--
-- Name: alg_run_output alg_run_output_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_run_output
    ADD CONSTRAINT alg_run_output_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_analysis_run(run_id) ON DELETE CASCADE;
--
-- Name: alg_uav_map_publish alg_uav_map_publish_primary_output_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_map_publish
    ADD CONSTRAINT alg_uav_map_publish_primary_output_id_fkey FOREIGN KEY (primary_output_id) REFERENCES public.alg_uav_run_output(output_id) ON DELETE RESTRICT;
--
-- Name: alg_uav_map_publish alg_uav_map_publish_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_map_publish
    ADD CONSTRAINT alg_uav_map_publish_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_uav_analysis_run(run_id) ON DELETE CASCADE;
--
-- Name: alg_uav_run_output alg_uav_run_output_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--
ALTER TABLE ONLY public.alg_uav_run_output
    ADD CONSTRAINT alg_uav_run_output_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.alg_uav_analysis_run(run_id) ON DELETE CASCADE;
--
-- PostgreSQL database dump complete
--
