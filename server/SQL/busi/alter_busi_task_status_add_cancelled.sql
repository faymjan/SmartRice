-- 现库：为 busi_prescription_task.status 增加 cancelled（全量拔根）
-- 在目标库执行一次即可。

ALTER TABLE public.busi_prescription_task
    DROP CONSTRAINT IF EXISTS busi_prescription_task_status_check;

ALTER TABLE public.busi_prescription_task
    ADD CONSTRAINT busi_prescription_task_status_check CHECK (
        status = ANY (ARRAY['draft', 'scene_ready', 'running', 'success', 'failed', 'cancelled'])
    );

COMMENT ON COLUMN public.busi_prescription_task.status IS 'draft|scene_ready|running|success|failed|cancelled';
