-- busi 任务异步清理 job（方案 B）
-- 执行：在目标库手动执行本文件。

SET client_encoding = 'UTF8';

CREATE TABLE IF NOT EXISTS public.busi_task_cleanup_job
(
    id               bigint        NOT NULL,
    task_id          bigint        NOT NULL,
    algorithm_mode   varchar(32)   NOT NULL DEFAULT '',
    status           varchar(32)   NOT NULL DEFAULT 'pending',
    -- pending | running | succeeded | failed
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
COMMENT ON COLUMN public.busi_task_cleanup_job.task_id IS '已删除的平台任务 id（无 FK）';
COMMENT ON COLUMN public.busi_task_cleanup_job.snapshot IS '清理所需快照：uploadTempDir、manifests、algorithm ids';

CREATE INDEX IF NOT EXISTS idx_busi_task_cleanup_job_status_created
    ON public.busi_task_cleanup_job (status, created_time);
CREATE INDEX IF NOT EXISTS idx_busi_task_cleanup_job_task_id
    ON public.busi_task_cleanup_job (task_id);
