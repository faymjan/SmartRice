-- PR #19 scope model correction: Shanghai service area is not a Farm.
-- Schema only.  No authoritative Shanghai geometry is bundled or inferred.
-- Apply only after the owner supplies a traceable Polygon/MultiPolygon + CRS.

CREATE TABLE IF NOT EXISTS public.spatial_service_area (
    id bigint PRIMARY KEY,
    area_code varchar(64) NOT NULL UNIQUE,
    area_name varchar(128) NOT NULL,
    boundary_geom geometry(MultiPolygon, 4326),
    crs varchar(32) NOT NULL DEFAULT 'EPSG:4326',
    source_provider varchar(128),
    source_service varchar(256),
    source_admin_code varchar(32),
    source_original_crs varchar(32),
    source_service_version varchar(128),
    source_retrieved_at timestamp(6) with time zone,
    source_payload_hash varchar(64),
    boundary_source varchar(512),
    boundary_version bigint NOT NULL DEFAULT 0,
    boundary_hash varchar(64),
    boundary_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED',
    status varchar(32) NOT NULL DEFAULT 'ACTIVE',
    create_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_spatial_service_area_boundary_status
      CHECK (boundary_status IN ('VALID','UNRESOLVED','INVALID'))
);

COMMENT ON TABLE public.spatial_service_area IS
  'Authoritative geographic service domain; never a Farm and never inferred from Farm/Field union';
COMMENT ON COLUMN public.spatial_service_area.boundary_source IS
  'Traceable LEVEL_A/LEVEL_B source description supplied by the data owner';

ALTER TABLE public.spatial_service_area
  ADD COLUMN IF NOT EXISTS source_provider varchar(128),
  ADD COLUMN IF NOT EXISTS source_service varchar(256),
  ADD COLUMN IF NOT EXISTS source_admin_code varchar(32),
  ADD COLUMN IF NOT EXISTS source_original_crs varchar(32),
  ADD COLUMN IF NOT EXISTS source_service_version varchar(128),
  ADD COLUMN IF NOT EXISTS source_retrieved_at timestamp(6) with time zone,
  ADD COLUMN IF NOT EXISTS source_payload_hash varchar(64);

COMMENT ON COLUMN public.spatial_service_area.source_payload_hash IS
  'SHA-256 of the exact provider response payload; credentials are never retained';
COMMENT ON COLUMN public.spatial_service_area.boundary_hash IS
  'SHA-256 of normalized target-CRS geometry WKB';

ALTER TABLE public.busi_prescription_task
  ADD COLUMN IF NOT EXISTS service_area_code varchar(64),
  ADD COLUMN IF NOT EXISTS service_area_version bigint,
  ADD COLUMN IF NOT EXISTS service_area_hash varchar(64);

ALTER TABLE public.tb_planting_plan
  ADD COLUMN IF NOT EXISTS service_area_code varchar(64),
  ADD COLUMN IF NOT EXISTS service_area_version bigint,
  ADD COLUMN IF NOT EXISTS service_area_hash varchar(64),
  ADD COLUMN IF NOT EXISTS soil_eligibility_status varchar(64),
  ADD COLUMN IF NOT EXISTS soil_eligibility_snapshot jsonb;

ALTER TABLE public.busi_prescription_task
  ADD COLUMN IF NOT EXISTS owner_resolution_status varchar(64);

ALTER TABLE public.tb_planting_plan
  ADD COLUMN IF NOT EXISTS owner_resolution_status varchar(64);

-- A persisted owner is deterministic evidence.  Legacy rows without one stay
-- individually fail-closed; no name/time/Field/Farm/default-admin inference.
UPDATE public.busi_prescription_task
SET owner_resolution_status = CASE
  WHEN owner_user_id IS NULL THEN 'UNRESOLVED_LEGACY'
  ELSE 'VERIFIED_PERSISTED_OWNER'
END
WHERE owner_resolution_status IS NULL;

UPDATE public.tb_planting_plan
SET owner_resolution_status = CASE
  WHEN owner_user_id IS NULL THEN 'UNRESOLVED_LEGACY'
  ELSE 'VERIFIED_PERSISTED_OWNER'
END
WHERE owner_resolution_status IS NULL;

ALTER TABLE public.busi_prescription_task
  ALTER COLUMN owner_resolution_status SET DEFAULT 'UNRESOLVED_LEGACY',
  ALTER COLUMN owner_resolution_status SET NOT NULL;

ALTER TABLE public.tb_planting_plan
  ALTER COLUMN owner_resolution_status SET DEFAULT 'UNRESOLVED_LEGACY',
  ALTER COLUMN owner_resolution_status SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_busi_task_history_owner
  ON public.busi_prescription_task(owner_user_id, create_time DESC)
  WHERE owner_user_id IS NOT NULL AND owner_resolution_status <> 'UNRESOLVED_LEGACY';

CREATE INDEX IF NOT EXISTS idx_planting_plan_history_owner
  ON public.tb_planting_plan(owner_user_id, create_time DESC)
  WHERE owner_user_id IS NOT NULL AND owner_resolution_status <> 'UNRESOLVED_LEGACY';

CREATE TABLE IF NOT EXISTS public.cultivation_soil_value_provenance (
    id bigint PRIMARY KEY,
    field_id bigint NOT NULL REFERENCES public.tb_soil_field(id) ON DELETE RESTRICT,
    soil_variable varchar(96) NOT NULL,
    value numeric(18,6) NOT NULL,
    unit varchar(32) NOT NULL,
    value_source varchar(32) NOT NULL,
    source_test_id bigint,
    interpolation_method varchar(32),
    method_params jsonb,
    source_sample_ids jsonb,
    source_sample_count integer,
    nearest_distance_m numeric(18,3),
    max_used_distance_m numeric(18,3),
    dataset_hash varchar(64) NOT NULL,
    generated_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_cultivation_soil_value_source
      CHECK (value_source IN ('MEASURED','INTERPOLATED')),
    CONSTRAINT ck_cultivation_soil_provenance_complete CHECK (
      (value_source='MEASURED' AND source_test_id IS NOT NULL)
      OR
      (value_source='INTERPOLATED' AND interpolation_method IS NOT NULL
       AND source_sample_ids IS NOT NULL AND source_sample_count IS NOT NULL
       AND nearest_distance_m IS NOT NULL AND max_used_distance_m IS NOT NULL
       AND method_params IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_cultivation_soil_value_field_variable
  ON public.cultivation_soil_value_provenance(field_id, soil_variable, generated_at DESC);

-- Reclassification is deliberately evidence-only.  No UPDATE farm_id statement
-- exists in this migration; only PROVABLY_* rows may be handled by a separately
-- reviewed owner-approved migration after the service-area boundary is available.
