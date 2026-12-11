-- 处方异步归档任务表（Java 业务侧写入 + 执行；失败自动重试，超限后运维手动重试）
-- 主键 ID 由业务侧雪花算法生成

SET client_encoding = 'UTF8';

CREATE TABLE IF NOT EXISTS public.tb_prescription_archive_task
(
    id                      bigint        NOT NULL,
    prescription_task_id    bigint        NOT NULL,
    archive_type            varchar(32)   NOT NULL,
    -- input_image | prescription_tif | preview_tif | analysis_pdf | thematic
    source_type             varchar(16)   NOT NULL,
    -- local_path | algorithm_rel
    source_path             varchar(1024) NOT NULL DEFAULT '',
    bucket                  varchar(128)  NOT NULL DEFAULT '',
    object_key              varchar(512)  NOT NULL DEFAULT '',
    status                  varchar(32)   NOT NULL DEFAULT 'pending',
    -- pending | running | success | failed | cancelled
    retry_count             int           NOT NULL DEFAULT 0,
    max_retry               int           NOT NULL DEFAULT 3,
    next_retry_at           timestamp(6),
    error_message           varchar(1024),
    started_time            timestamp(6),
    finished_time           timestamp(6),
    created_time            timestamp(6)  NOT NULL DEFAULT NOW(),
    updated_time            timestamp(6)  NOT NULL DEFAULT NOW(),

    CONSTRAINT tb_prescription_archive_task_pkey PRIMARY KEY (id),
    CONSTRAINT uk_prescription_archive_task_type UNIQUE (prescription_task_id, archive_type)
);

CREATE INDEX IF NOT EXISTS idx_prescription_archive_status_updated
    ON public.tb_prescription_archive_task (status, updated_time);

CREATE INDEX IF NOT EXISTS idx_prescription_archive_task_id
    ON public.tb_prescription_archive_task (prescription_task_id);

COMMENT ON TABLE public.tb_prescription_archive_task IS '处方产物异步归档台账：success 后把本地产物/算法产物上传 MinIO 长期保存';
COMMENT ON COLUMN public.tb_prescription_archive_task.prescription_task_id IS '业务处方任务 ID（雪花）';
COMMENT ON COLUMN public.tb_prescription_archive_task.archive_type IS '归档项类型：input_image|prescription_tif|preview_tif|analysis_pdf|thematic';
COMMENT ON COLUMN public.tb_prescription_archive_task.source_type IS '来源：local_path（Java 本地盘）| algorithm_rel（Python 产物相对路径）';
COMMENT ON COLUMN public.tb_prescription_archive_task.object_key IS 'MinIO 对象键，如 prescription/{taskId}/input/image.tif';
COMMENT ON COLUMN public.tb_prescription_archive_task.status IS 'pending|running|success|failed|cancelled';
COMMENT ON COLUMN public.tb_prescription_archive_task.retry_count IS '已自动重试次数';
COMMENT ON COLUMN public.tb_prescription_archive_task.max_retry IS '自动重试上限；超出后需运维手动重试';
COMMENT ON COLUMN public.tb_prescription_archive_task.next_retry_at IS '下次自动重试时间（退避）';
