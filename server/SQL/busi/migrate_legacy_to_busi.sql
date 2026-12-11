-- =============================================================================
-- B4：旧处方 / RGB 算法账本 → busi_*（手工执行；幂等，不覆盖已有 busi 行）
-- 方案①：task + file + field + cog + zip + archive + alg_rgb_*
-- =============================================================================

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------------
-- 1) 主表
-- ---------------------------------------------------------------------------
INSERT INTO public.busi_prescription_task (
    id, task_name, task_desc, status, algorithm_mode,
    field_count, total_area, aoi_geojson, rep_location, input_params,
    scene_search_status, candidate_scenes, selected_scene_id,
    algorithm_task_id, algorithm_report_id, execution_mode,
    result_summary, result_json, artifact_manifest, error_message,
    progress, progress_message,
    zip_package, archive_manifest, cog_transfer,
    analyze_start_time, analyze_end_time,
    create_time, update_time, create_by, update_by, remark
)
SELECT
    t.id,
    t.task_name,
    t.task_desc,
    t.status,
    t.algorithm_mode,
    t.field_count,
    t.total_area,
    t.aoi_geojson,
    t.rep_location,
    t.input_params,
    t.scene_search_status,
    t.candidate_scenes,
    t.selected_scene_id,
    t.algorithm_task_id,
    t.algorithm_report_id,
    t.execution_mode,
    t.result_summary,
    t.result_json,
    t.artifact_manifest,
    t.error_message,
    t.progress,
    t.progress_message,
    '{}'::jsonb,
    '{}'::jsonb,
    '{}'::jsonb,
    t.analyze_start_time,
    t.analyze_end_time,
    t.create_time,
    t.update_time,
    t.create_by,
    t.update_by,
    t.remark
FROM public.tb_prescription_task t
WHERE NOT EXISTS (
    SELECT 1 FROM public.busi_prescription_task b WHERE b.id = t.id
);

-- ---------------------------------------------------------------------------
-- 2) 文件 / 田块
-- ---------------------------------------------------------------------------
INSERT INTO public.busi_prescription_task_file (
    id, task_id, file_role, original_name, storage_path, file_size, mime_type,
    create_time, update_time, create_by, update_by, remark
)
SELECT
    f.id, f.task_id, f.file_role, f.original_name, f.storage_path, f.file_size, f.mime_type,
    f.create_time, f.update_time, f.create_by, f.update_by, f.remark
FROM public.tb_prescription_task_file f
WHERE NOT EXISTS (
    SELECT 1 FROM public.busi_prescription_task_file b WHERE b.id = f.id
);

INSERT INTO public.busi_prescription_task_field (
    id, task_id, field_id, field_name, field_code, crop_type, area, sort,
    create_time, update_time, create_by, update_by, remark
)
SELECT
    f.id, f.task_id, f.field_id, f.field_name, f.field_code, f.crop_type, f.area, f.sort,
    f.create_time, f.update_time, f.create_by, f.update_by, f.remark
FROM public.tb_prescription_task_field f
WHERE NOT EXISTS (
    SELECT 1 FROM public.busi_prescription_task_field b WHERE b.id = f.id
);

-- ---------------------------------------------------------------------------
-- 3) COG → cog_transfer（仅空 JSONB）
-- ---------------------------------------------------------------------------
UPDATE public.busi_prescription_task b
SET cog_transfer = jsonb_build_object(
        'status', c.status,
        'progress', c.progress,
        'message', c.message,
        'errorMessage', c.error_message,
        'retryCount', c.retry_count,
        'cogTaskId', c.cog_task_id,
        'sourcePath', c.source_path,
        'cogPath', c.cog_path,
        'cogSize', c.cog_size,
        'bbox', c.bbox,
        'width', c.width,
        'height', c.height,
        'crs', c.crs
    ),
    update_time = NOW()
FROM public.tb_cog_transfer_task c
WHERE c.prescription_task_id = b.id
  AND (b.cog_transfer IS NULL
       OR b.cog_transfer = '{}'::jsonb
       OR COALESCE(b.cog_transfer->>'status', '') = '');

-- ---------------------------------------------------------------------------
-- 4) ZIP 账本 → zip_package（按 artifact_type 嵌套；仅空 JSONB）
-- ---------------------------------------------------------------------------
UPDATE public.busi_prescription_task b
SET zip_package = COALESCE((
    SELECT jsonb_object_agg(
               p.artifact_type,
               jsonb_build_object(
                   'status', p.status,
                   'bucket', p.bucket,
                   'objectKey', p.object_key,
                   'sizeBytes', p.size_bytes,
                   'etag', p.etag,
                   'contentType', p.content_type,
                   'jobId', p.job_id,
                   'errorMessage', p.error_message,
                   'algorithmRunId', p.algorithm_run_id,
                   'readyTime', p.ready_time
               )
           )
    FROM public.tb_prescription_artifact_package p
    WHERE p.prescription_task_id = b.id
), '{}'::jsonb),
    update_time = NOW()
WHERE (b.zip_package IS NULL OR b.zip_package = '{}'::jsonb)
  AND EXISTS (
      SELECT 1 FROM public.tb_prescription_artifact_package p
      WHERE p.prescription_task_id = b.id
  );

-- ---------------------------------------------------------------------------
-- 5) 归档 → archive_manifest.items（仅空 JSONB）
-- ---------------------------------------------------------------------------
UPDATE public.busi_prescription_task b
SET archive_manifest = jsonb_build_object(
        'items', COALESCE((
            SELECT jsonb_agg(
                       jsonb_build_object(
                           'id', a.id,
                           'archiveType', a.archive_type,
                           'sourceType', a.source_type,
                           'sourcePath', a.source_path,
                           'bucket', a.bucket,
                           'objectKey', a.object_key,
                           'status', a.status,
                           'retryCount', a.retry_count,
                           'maxRetry', a.max_retry,
                           'errorMessage', a.error_message,
                           'startedTime', a.started_time,
                           'finishedTime', a.finished_time,
                           'createdTime', a.created_time,
                           'updatedTime', a.updated_time
                       )
                       ORDER BY a.archive_type
                   )
            FROM public.tb_prescription_archive_task a
            WHERE a.prescription_task_id = b.id
        ), '[]'::jsonb)
    ),
    update_time = NOW()
WHERE (b.archive_manifest IS NULL OR b.archive_manifest = '{}'::jsonb)
  AND EXISTS (
      SELECT 1 FROM public.tb_prescription_archive_task a
      WHERE a.prescription_task_id = b.id
  );

-- ---------------------------------------------------------------------------
-- 6) alg_rgb_analysis_run → busi_analysis_run
-- ---------------------------------------------------------------------------
INSERT INTO public.busi_analysis_run (
    run_id, algorithm_type, run_type, status, platform_task_id,
    progress_external_task_id, task_dir,
    input_snapshot, result_snapshot, candidates, outputs_index,
    error_summary, extras, caller_system,
    created_time, updated_time, completed_time
)
SELECT
    r.run_id,
    'rgb',
    COALESCE(NULLIF(r.run_type, ''), 'legacy_rgb'),
    COALESCE(NULLIF(r.status, ''), 'created'),
    CASE
        WHEN r.task_dir ~ '^[0-9]+$' THEN r.task_dir::bigint
        WHEN r.progress_external_task_id ~ '^[0-9]+$' THEN r.progress_external_task_id::bigint
        ELSE NULL
    END,
    r.progress_external_task_id,
    r.task_dir,
    COALESCE(r.input_snapshot, '{}'::jsonb),
    COALESCE(r.result_snapshot, '{}'::jsonb),
    '[]'::jsonb,
    COALESCE(r.outputs_index, '[]'::jsonb),
    COALESCE(r.error_summary, '{}'::jsonb),
    jsonb_strip_nulls(jsonb_build_object(
        'session_id', r.session_id,
        'ui_hint', r.ui_hint,
        'alg_job_id', r.alg_job_id,
        'migrated_from', 'alg_rgb_analysis_run'
    )),
    COALESCE(NULLIF(r.caller_system, ''), 'smart-rice'),
    r.created_time,
    r.updated_time,
    r.completed_time
FROM public.alg_rgb_analysis_run r
WHERE NOT EXISTS (
    SELECT 1 FROM public.busi_analysis_run b WHERE b.run_id = r.run_id
);

-- 若 outputs_index 为空，用 alg_rgb_run_output 回填
UPDATE public.busi_analysis_run b
SET outputs_index = COALESCE((
    SELECT jsonb_agg(
               jsonb_build_object(
                   'outputId', o.output_id,
                   'storageRole', o.storage_role,
                   'filePathAbs', o.file_path_abs,
                   'filePathRel', o.file_path_rel,
                   'cogPathAbs', o.cog_path_abs,
                   'mimeType', o.mime_type,
                   'sizeBytes', o.size_bytes,
                   'checksumSha256', o.checksum_sha256,
                   'isPrimary', o.is_primary,
                   'wmsEligible', o.wms_eligible,
                   'georeference', o.georeference,
                   'fileMeta', o.file_meta
               )
               ORDER BY o.output_id
           )
    FROM public.alg_rgb_run_output o
    WHERE o.run_id = b.run_id
), '[]'::jsonb),
    updated_time = NOW()
WHERE b.algorithm_type = 'rgb'
  AND (b.outputs_index IS NULL OR b.outputs_index = '[]'::jsonb)
  AND EXISTS (SELECT 1 FROM public.alg_rgb_run_output o WHERE o.run_id = b.run_id);

-- ---------------------------------------------------------------------------
-- 7) alg_rgb_map_publish → busi_map_publish
-- ---------------------------------------------------------------------------
INSERT INTO public.busi_map_publish (
    publish_id, run_id, layer_kind, output_role,
    geoserver, publish_state, legend_snapshot, is_published,
    created_time, updated_time
)
SELECT
    m.publish_id,
    m.run_id,
    COALESCE(NULLIF(m.layer_kind, ''), 'prescription_map'),
    CASE WHEN m.primary_output_id IS NULL THEN NULL ELSE m.primary_output_id::text END,
    COALESCE(m.geoserver, '{}'::jsonb),
    COALESCE(m.publish_state, '{}'::jsonb),
    COALESCE(m.legend_snapshot, '{}'::jsonb),
    COALESCE(m.is_published, false),
    m.created_time,
    m.updated_time
FROM public.alg_rgb_map_publish m
WHERE NOT EXISTS (
    SELECT 1 FROM public.busi_map_publish b WHERE b.publish_id = m.publish_id
);

-- 抽样核对（手工）：
-- SELECT COUNT(*) FROM busi_prescription_task;
-- SELECT COUNT(*) FROM busi_prescription_task_file;
-- SELECT COUNT(*) FROM busi_analysis_run WHERE algorithm_type='rgb';
-- SELECT id, zip_package, archive_manifest, cog_transfer FROM busi_prescription_task LIMIT 5;
