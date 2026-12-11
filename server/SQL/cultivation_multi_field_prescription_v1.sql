-- CULTIVATION_MULTI_FIELD_PRESCRIPTION_V1
-- Forward-only and fail-closed.  It deliberately does not guess historical
-- field ownership from coordinate proximity or containment.
BEGIN;

CREATE TABLE IF NOT EXISTS public.sampling_datasets (
    id bigint PRIMARY KEY,
    farm_id bigint NOT NULL REFERENCES public.busi_farm(id),
    field_id bigint NOT NULL REFERENCES public.tb_soil_field(id),
    dataset_name varchar(160) NOT NULL,
    season_id bigint,
    sampling_date date NOT NULL,
    source_type varchar(32) NOT NULL,
    source_reference varchar(512),
    provenance jsonb NOT NULL DEFAULT '{}'::jsonb,
    dataset_checksum varchar(64) NOT NULL,
    point_count integer NOT NULL DEFAULT 0 CHECK (point_count >= 0),
    status varchar(24) NOT NULL DEFAULT 'STAGING',
    validation_status varchar(32) NOT NULL DEFAULT 'PENDING',
    created_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by bigint,
    CONSTRAINT ck_sampling_dataset_status CHECK (status IN ('STAGING','VALIDATING','ACTIVE','INVALID','SUPERSEDED')),
    CONSTRAINT ck_sampling_dataset_validation CHECK (validation_status IN ('PENDING','VALID','INVALID')),
    CONSTRAINT uk_sampling_dataset_field_checksum UNIQUE (field_id, dataset_checksum),
    CONSTRAINT uk_sampling_dataset_id_field UNIQUE (id, field_id)
);

ALTER TABLE public.sampling_datasets ADD COLUMN IF NOT EXISTS dataset_name varchar(160);
ALTER TABLE public.sampling_datasets ADD COLUMN IF NOT EXISTS provenance jsonb NOT NULL DEFAULT '{}'::jsonb;
UPDATE public.sampling_datasets
SET dataset_name = COALESCE(NULLIF(dataset_name, ''), 'Sampling dataset ' || id::text)
WHERE dataset_name IS NULL OR dataset_name = '';
ALTER TABLE public.sampling_datasets ALTER COLUMN dataset_name SET NOT NULL;

ALTER TABLE public.tb_soil_nutrient ADD COLUMN IF NOT EXISTS sampling_dataset_id bigint;
ALTER TABLE public.tb_soil_nutrient ADD COLUMN IF NOT EXISTS field_id bigint;
ALTER TABLE public.tb_soil_nutrient ADD COLUMN IF NOT EXISTS binding_status varchar(24) NOT NULL DEFAULT 'UNBOUND';

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='uk_soil_field_id_farm') THEN
    ALTER TABLE public.tb_soil_field
      ADD CONSTRAINT uk_soil_field_id_farm UNIQUE (id, farm_id);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='uk_sampling_dataset_id_field_farm') THEN
    ALTER TABLE public.sampling_datasets
      ADD CONSTRAINT uk_sampling_dataset_id_field_farm UNIQUE (id, field_id, farm_id);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_sampling_dataset_field_farm') THEN
    ALTER TABLE public.sampling_datasets
      ADD CONSTRAINT fk_sampling_dataset_field_farm
      FOREIGN KEY (field_id, farm_id)
      REFERENCES public.tb_soil_field(id, farm_id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_soil_nutrient_dataset_field') THEN
    ALTER TABLE public.tb_soil_nutrient
      ADD CONSTRAINT fk_soil_nutrient_dataset_field
      FOREIGN KEY (sampling_dataset_id, field_id)
      REFERENCES public.sampling_datasets(id, field_id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='ck_soil_nutrient_binding_status') THEN
    ALTER TABLE public.tb_soil_nutrient
      ADD CONSTRAINT ck_soil_nutrient_binding_status
      CHECK (binding_status IN ('BOUND','UNBOUND')) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='ck_soil_nutrient_binding_complete') THEN
    ALTER TABLE public.tb_soil_nutrient
      ADD CONSTRAINT ck_soil_nutrient_binding_complete CHECK (
        (binding_status='BOUND' AND sampling_dataset_id IS NOT NULL AND field_id IS NOT NULL)
        OR
        (binding_status='UNBOUND' AND sampling_dataset_id IS NULL AND field_id IS NULL)
      ) NOT VALID;
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_sampling_datasets_field_active
  ON public.sampling_datasets(field_id, sampling_date DESC)
  WHERE status='ACTIVE' AND validation_status='VALID';
CREATE INDEX IF NOT EXISTS idx_soil_nutrient_dataset_membership
  ON public.tb_soil_nutrient(sampling_dataset_id, field_id)
  WHERE binding_status='BOUND';

CREATE TABLE IF NOT EXISTS public.sampling_point_migration_audit (
    id bigint PRIMARY KEY,
    point_id bigint NOT NULL,
    old_metadata jsonb NOT NULL,
    new_dataset_id bigint,
    field_id bigint,
    binding_reason varchar(64) NOT NULL,
    confidence varchar(24) NOT NULL,
    created_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_sampling_migration_confidence CHECK (confidence IN ('EXPLICIT','DETERMINISTIC','UNBOUND'))
);

CREATE UNIQUE INDEX IF NOT EXISTS uk_sampling_point_migration_audit_point
  ON public.sampling_point_migration_audit(point_id);

CREATE TABLE IF NOT EXISTS public.soil_field_sampling_binding (
    id bigint PRIMARY KEY,
    farm_id bigint NOT NULL,
    field_id bigint NOT NULL,
    sampling_dataset_id bigint NOT NULL,
    status varchar(16) NOT NULL DEFAULT 'ACTIVE',
    provenance_type varchar(32) NOT NULL,
    provenance_reference varchar(512) NOT NULL,
    bound_by bigint,
    bound_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    unbound_at timestamp(6),
    replaced_by_binding_id bigint,
    CONSTRAINT fk_soil_field_sampling_binding_field
      FOREIGN KEY (field_id, farm_id)
      REFERENCES public.tb_soil_field(id, farm_id),
    CONSTRAINT fk_soil_field_sampling_binding_dataset
      FOREIGN KEY (sampling_dataset_id, field_id, farm_id)
      REFERENCES public.sampling_datasets(id, field_id, farm_id),
    CONSTRAINT fk_soil_field_sampling_binding_replacement
      FOREIGN KEY (replaced_by_binding_id)
      REFERENCES public.soil_field_sampling_binding(id),
    CONSTRAINT ck_soil_field_sampling_binding_status
      CHECK (status IN ('ACTIVE','INACTIVE')),
    CONSTRAINT ck_soil_field_sampling_binding_lifecycle CHECK (
      (status='ACTIVE' AND unbound_at IS NULL)
      OR
      (status='INACTIVE' AND unbound_at IS NOT NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS uk_soil_field_sampling_binding_active
  ON public.soil_field_sampling_binding(field_id)
  WHERE status='ACTIVE';
CREATE INDEX IF NOT EXISTS idx_soil_field_sampling_binding_dataset
  ON public.soil_field_sampling_binding(sampling_dataset_id, status);

ALTER TABLE public.tb_planting_plan_field ADD COLUMN IF NOT EXISTS sampling_dataset_id bigint;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_planting_plan_field_sampling_dataset') THEN
    ALTER TABLE public.tb_planting_plan_field
      ADD CONSTRAINT fk_planting_plan_field_sampling_dataset
      FOREIGN KEY (sampling_dataset_id, field_id)
      REFERENCES public.sampling_datasets(id, field_id) NOT VALID;
  END IF;
END $$;

-- Existing points stay unusable unless a separate, reviewed migration supplies
-- authoritative field and import-batch metadata.  This audit makes that
-- fail-closed disposition explicit without mutating scientific source values.
INSERT INTO public.sampling_point_migration_audit
  (id, point_id, old_metadata, new_dataset_id, field_id, binding_reason, confidence)
SELECT n.id, n.id,
       jsonb_build_object('raw_no', n.raw_no, 'admin_code_no', n.admin_code_no,
                          'longitude', n.longitude, 'latitude', n.latitude,
                          'create_time', n.create_time),
       NULL, NULL, 'LEGACY_METADATA_INSUFFICIENT', 'UNBOUND'
FROM public.tb_soil_nutrient n
WHERE n.binding_status='UNBOUND'
  AND NOT EXISTS (SELECT 1 FROM public.sampling_point_migration_audit a WHERE a.point_id=n.id);

-- Existing rows remain UNBOUND.  The migration deliberately performs no
-- coordinate-based, nearest-field, or default-dataset backfill.
ALTER TABLE public.sampling_datasets VALIDATE CONSTRAINT fk_sampling_dataset_field_farm;
ALTER TABLE public.tb_soil_nutrient VALIDATE CONSTRAINT fk_soil_nutrient_dataset_field;
ALTER TABLE public.tb_soil_nutrient VALIDATE CONSTRAINT ck_soil_nutrient_binding_status;
ALTER TABLE public.tb_soil_nutrient VALIDATE CONSTRAINT ck_soil_nutrient_binding_complete;
ALTER TABLE public.tb_planting_plan_field VALIDATE CONSTRAINT fk_planting_plan_field_sampling_dataset;

COMMENT ON TABLE public.sampling_datasets IS 'Explicit field-bound sampling batch; no cross-field membership.';
COMMENT ON COLUMN public.tb_soil_nutrient.binding_status IS 'BOUND only when sampling_dataset_id + field_id have authoritative explicit membership; UNBOUND fails closed.';
COMMENT ON TABLE public.soil_field_sampling_binding IS 'Auditable current Field to sampling-dataset selection; exactly one ACTIVE row per field.';
COMMENT ON COLUMN public.tb_planting_plan_field.sampling_dataset_id IS 'Immutable dataset snapshot selected for this plan field; NULL legacy rows fail closed.';

COMMIT;
