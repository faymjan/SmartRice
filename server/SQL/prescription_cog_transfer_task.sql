-- 处方输入影像 COG 转换任务表（Java 侧台账；Python 算法服务执行转换，Java 轮询/重试）

SET client_encoding = 'UTF8';

CREATE TABLE IF NOT EXISTS public.tb_cog_transfer_task
(
    id                      bigint        NOT NULL,
    prescription_task_id    bigint        NOT NULL,
    status                  varchar(32)   NOT NULL DEFAULT 'pending',
    -- pending | running | success | failed
    progress                int           NOT NULL DEFAULT 0,
    message                 varchar(512),
    error_message           varchar(1024),
    retry_count             int           NOT NULL DEFAULT 0,
    cog_task_id             varchar(128),
    -- Python 侧转换任务 id（/rgb/cog/convert 返回）
    source_path             varchar(1024) NOT NULL DEFAULT '',
    cog_path                varchar(1024) NOT NULL DEFAULT '',
    cog_size                bigint,
    bbox                    varchar(256),
    width                   int,
    height                  int,
    crs                     varchar(128),
    create_time             timestamp(6)  NOT NULL DEFAULT NOW(),
    update_time             timestamp(6)  NOT NULL DEFAULT NOW(),
    finish_time             timestamp(6),

    CONSTRAINT tb_cog_transfer_task_pkey PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS idx_cog_transfer_task_status
    ON public.tb_cog_transfer_task (status, update_time);

COMMENT ON TABLE public.tb_cog_transfer_task IS '处方输入影像 COG 转换任务：上传后异步转 EPSG:4326 COG 供前端动态切片预览';
COMMENT ON COLUMN public.tb_cog_transfer_task.prescription_task_id IS '业务处方任务 ID（雪花）';
COMMENT ON COLUMN public.tb_cog_transfer_task.status IS 'pending|running|success|failed';
COMMENT ON COLUMN public.tb_cog_transfer_task.cog_task_id IS 'Python 侧转换任务 ID（/rgb/cog/convert 返回）';
COMMENT ON COLUMN public.tb_cog_transfer_task.bbox IS '转换后 EPSG:4326 范围 [w,s,e,n]';
