-- 种植方案 PDF MinIO 对象键（阶段 6）
-- 桶：smart-rice-images；键：planting-plan/{id}/result_plan.pdf

ALTER TABLE public.tb_planting_plan
    ADD COLUMN IF NOT EXISTS pdf_object_key varchar(512) DEFAULT NULL;

COMMENT ON COLUMN public.tb_planting_plan.pdf_object_key IS 'MinIO 对象键，如 planting-plan/{id}/result_plan.pdf';
