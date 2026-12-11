-- Phase 7B: explicit LOCAL_ONLY QA-data isolation metadata.
-- Safe for repeated local execution. This migration does not delete data.

BEGIN;

ALTER TABLE public.busi_prescription_task
    ADD COLUMN IF NOT EXISTS test_only boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS test_run_id varchar(128);

ALTER TABLE public.tb_planting_plan
    ADD COLUMN IF NOT EXISTS test_only boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS test_run_id varchar(128);

ALTER TABLE public.tb_soil_field
    ADD COLUMN IF NOT EXISTS test_only boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS test_run_id varchar(128);

UPDATE public.busi_prescription_task
SET test_only = true,
    test_run_id = CASE
        WHEN task_name LIKE 'TEST_ONLY Phase4C %' THEN 'legacy-phase4c'
        WHEN task_name LIKE 'TEST_ONLY Phase6C %' THEN 'legacy-phase6c'
        ELSE 'legacy-explicit-test-only'
    END
WHERE test_only = false
  AND (task_name LIKE 'TEST_ONLY Phase4C %' OR task_name LIKE 'TEST_ONLY Phase6C %');

UPDATE public.tb_planting_plan
SET test_only = true,
    test_run_id = CASE
        WHEN remark LIKE 'TEST_ONLY Phase 2;%safe to remove after review' THEN 'legacy-phase2'
        WHEN remark LIKE 'TEST_ONLY Phase 4A.1;%safe to remove after review' THEN 'legacy-phase4a1'
        WHEN remark LIKE 'TEST_ONLY Phase 4B;%safe to remove after review' THEN 'legacy-phase4b'
        ELSE 'legacy-explicit-test-only'
    END
WHERE test_only = false
  AND (
      remark LIKE 'TEST_ONLY Phase 2;%safe to remove after review'
      OR remark LIKE 'TEST_ONLY Phase 4A.1;%safe to remove after review'
      OR remark LIKE 'TEST_ONLY Phase 4B;%safe to remove after review'
  );

UPDATE public.tb_soil_field
SET test_only = true,
    test_run_id = 'legacy-phase6d'
WHERE test_only = false
  AND name IN (
      'TEST_ONLY Phase6D 数据闭环田块 A（已验证更新）',
      'TEST_ONLY Phase6D 空状态田块'
  )
  AND remark = 'TEST_ONLY Phase6D logical farm scope; LOCAL_ONLY QA data';

CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_test_only
    ON public.busi_prescription_task (test_only, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_busi_prescription_task_test_run_id
    ON public.busi_prescription_task (test_run_id) WHERE test_only = true;
CREATE INDEX IF NOT EXISTS idx_tb_planting_plan_test_only
    ON public.tb_planting_plan (test_only, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_tb_planting_plan_test_run_id
    ON public.tb_planting_plan (test_run_id) WHERE test_only = true;
CREATE INDEX IF NOT EXISTS idx_tb_soil_field_test_only
    ON public.tb_soil_field (test_only, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_tb_soil_field_test_run_id
    ON public.tb_soil_field (test_run_id) WHERE test_only = true;

COMMENT ON COLUMN public.busi_prescription_task.test_only IS 'LOCAL_ONLY QA/test marker; normal product lists exclude true';
COMMENT ON COLUMN public.busi_prescription_task.test_run_id IS 'Unique QA run lineage, e.g. phase7b-20260824-ab12cd';
COMMENT ON COLUMN public.tb_planting_plan.test_only IS 'LOCAL_ONLY QA/test marker; normal product lists exclude true';
COMMENT ON COLUMN public.tb_planting_plan.test_run_id IS 'Unique QA run lineage';
COMMENT ON COLUMN public.tb_soil_field.test_only IS 'LOCAL_ONLY QA/test marker; normal product lists exclude true';
COMMENT ON COLUMN public.tb_soil_field.test_run_id IS 'Unique QA run lineage';

COMMIT;
