-- 处方产物包表（ZIP 等异步打包上传 MinIO 后落库）
-- Python 算法侧写入；Java 业务侧只读（预签名下载 / 运维展示）
-- 主键 ID 由业务侧雪花算法生成

SET client_encoding = 'UTF8';

CREATE TABLE IF NOT EXISTS public.tb_prescription_artifact_package
(
    id                      bigint       NOT NULL,
    prescription_task_id    bigint       NOT NULL,
    artifact_type           varchar(32)  NOT NULL DEFAULT 'zip',
    -- zip | ...
    algorithm_run_id        bigint,
    bucket                  varchar(128) NOT NULL DEFAULT '',
    object_key              varchar(512) NOT NULL DEFAULT '',
    status                  varchar(32)  NOT NULL DEFAULT 'pending',
    -- pending | running | ready | failed
    size_bytes              bigint,
    etag                    varchar(128),
    content_type            varchar(128),
    job_id                  varchar(128),
    error_message           varchar(1024),
    created_time            timestamp(6) NOT NULL DEFAULT NOW(),
    updated_time            timestamp(6) NOT NULL DEFAULT NOW(),
    ready_time              timestamp(6),

    CONSTRAINT tb_prescription_artifact_package_pkey PRIMARY KEY (id),
    CONSTRAINT uk_prescription_artifact_package_task_type UNIQUE (prescription_task_id, artifact_type)
);

CREATE INDEX IF NOT EXISTS idx_prescription_artifact_package_run
    ON public.tb_prescription_artifact_package (algorithm_run_id);

CREATE INDEX IF NOT EXISTS idx_prescription_artifact_package_status_updated
    ON public.tb_prescription_artifact_package (status, updated_time);

COMMENT ON TABLE public.tb_prescription_artifact_package IS '处方产物包（异步 ZIP 等）：任务与 MinIO 对象映射';
COMMENT ON COLUMN public.tb_prescription_artifact_package.prescription_task_id IS '业务处方任务 ID（雪花）';
COMMENT ON COLUMN public.tb_prescription_artifact_package.artifact_type IS '产物类型：zip 等';
COMMENT ON COLUMN public.tb_prescription_artifact_package.algorithm_run_id IS '算法侧 run_id';
COMMENT ON COLUMN public.tb_prescription_artifact_package.object_key IS 'MinIO 对象键，如 prescription/{taskId}/dji.zip';
COMMENT ON COLUMN public.tb_prescription_artifact_package.status IS 'pending|running|ready|failed';
