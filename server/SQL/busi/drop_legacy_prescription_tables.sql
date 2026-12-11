-- =============================================================================
-- B7：DROP 旧处方相关表 + RGB 旧 run（方案① + 用户确认 A/B 组）
-- 前置：migrate_legacy_to_busi.sql 已验收；代码已脱钩旧表
-- =============================================================================

SET client_encoding = 'UTF8';

-- A 组：处方台账
DROP TABLE IF EXISTS public.tb_prescription_artifact_package CASCADE;
DROP TABLE IF EXISTS public.tb_cog_transfer_task CASCADE;
DROP TABLE IF EXISTS public.tb_prescription_archive_task CASCADE;
DROP TABLE IF EXISTS public.tb_prescription_task_file CASCADE;
DROP TABLE IF EXISTS public.tb_prescription_task_field CASCADE;
DROP TABLE IF EXISTS public.tb_prescription_task CASCADE;

-- B 组：RGB 算法旧 run
DROP TABLE IF EXISTS public.alg_rgb_run_output CASCADE;
DROP TABLE IF EXISTS public.alg_rgb_map_publish CASCADE;
DROP TABLE IF EXISTS public.alg_rgb_analysis_run CASCADE;
