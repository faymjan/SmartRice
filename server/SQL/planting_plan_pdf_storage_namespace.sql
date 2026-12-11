-- Planting-plan PDF execution/storage ownership contract.
-- Existing rows remain NULL and retain legacy read behavior; every new
-- submission records its bucket before becoming visible as running.
ALTER TABLE public.tb_planting_plan
    ADD COLUMN IF NOT EXISTS execution_storage_namespace varchar(512);

COMMENT ON COLUMN public.tb_planting_plan.execution_storage_namespace IS
    '创建/推进该任务的对象存储 bucket@endpoint；防止多个本地运行实例争抢同一 DB 任务';

CREATE INDEX IF NOT EXISTS idx_planting_plan_running_storage_namespace
    ON public.tb_planting_plan (execution_storage_namespace, update_time)
    WHERE status = 'running';
