-- Phase 6D: align existing LOCAL/business schemas with soil_field_profile.sql.
-- Idempotent, data-preserving, and safe to re-run. No seed/demo rows are inserted.

CREATE INDEX IF NOT EXISTS idx_soil_field_profile_field_id
    ON public.tb_soil_field_profile (field_id);
CREATE INDEX IF NOT EXISTS idx_soil_field_profile_current
    ON public.tb_soil_field_profile (field_id, is_current);
CREATE UNIQUE INDEX IF NOT EXISTS uk_soil_field_profile_one_current
    ON public.tb_soil_field_profile (field_id)
    WHERE is_current = 1;

CREATE INDEX IF NOT EXISTS idx_soil_field_farming_record_field_id
    ON public.tb_soil_field_farming_record (field_id);
CREATE INDEX IF NOT EXISTS idx_soil_field_farming_record_profile_id
    ON public.tb_soil_field_farming_record (profile_id);
CREATE INDEX IF NOT EXISTS idx_soil_field_farming_record_date
    ON public.tb_soil_field_farming_record (field_id, activity_date DESC);
CREATE INDEX IF NOT EXISTS idx_soil_field_farming_record_type
    ON public.tb_soil_field_farming_record (field_id, activity_type);

CREATE INDEX IF NOT EXISTS idx_soil_field_metric_history_query
    ON public.tb_soil_field_metric_history (field_id, metric_code, obs_date);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_soil_field_profile_field') THEN
        ALTER TABLE public.tb_soil_field_profile
            ADD CONSTRAINT fk_soil_field_profile_field
            FOREIGN KEY (field_id) REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_soil_field_farming_record_field') THEN
        ALTER TABLE public.tb_soil_field_farming_record
            ADD CONSTRAINT fk_soil_field_farming_record_field
            FOREIGN KEY (field_id) REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_soil_field_farming_record_profile') THEN
        ALTER TABLE public.tb_soil_field_farming_record
            ADD CONSTRAINT fk_soil_field_farming_record_profile
            FOREIGN KEY (profile_id) REFERENCES public.tb_soil_field_profile (id) ON DELETE RESTRICT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_soil_field_metric_history_field') THEN
        ALTER TABLE public.tb_soil_field_metric_history
            ADD CONSTRAINT fk_soil_field_metric_history_field
            FOREIGN KEY (field_id) REFERENCES public.tb_soil_field (id) ON DELETE RESTRICT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_soil_field_metric_history_profile') THEN
        ALTER TABLE public.tb_soil_field_metric_history
            ADD CONSTRAINT fk_soil_field_metric_history_profile
            FOREIGN KEY (profile_id) REFERENCES public.tb_soil_field_profile (id) ON DELETE RESTRICT;
    END IF;
END $$;
