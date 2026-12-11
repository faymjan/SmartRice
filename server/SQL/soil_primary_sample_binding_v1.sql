-- Binding provenance is independent from Cultivation execution readiness.
-- No source measurements, coordinates, historical dataset memberships or IDs change.
CREATE TABLE IF NOT EXISTS public.soil_primary_sample_source (
    sample_point_id bigint PRIMARY KEY REFERENCES public.tb_soil_nutrient(id),
    farm_id bigint NOT NULL REFERENCES public.busi_farm(id),
    source_sha256 varchar(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    source_reference text NOT NULL,
    source_sheet varchar(120) NOT NULL,
    source_row integer NOT NULL CHECK (source_row > 1),
    context jsonb NOT NULL,
    migration_version varchar(100) NOT NULL,
    verified_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (sample_point_id, farm_id),
    UNIQUE (source_sha256, source_sheet, source_row)
);
CREATE TABLE IF NOT EXISTS public.soil_field_primary_sample (
    field_id bigint PRIMARY KEY,
    farm_id bigint NOT NULL,
    sample_point_id bigint NOT NULL UNIQUE,
    original_containing_field_id bigint REFERENCES public.tb_soil_field(id),
    original_bound_field_id bigint REFERENCES public.tb_soil_field(id),
    assignment_type varchar(64) NOT NULL CHECK (assignment_type IN ('IN_FIELD_MEASURED','REDISTRIBUTED_SURPLUS_REAL_SAMPLE')),
    assignment_policy varchar(100) NOT NULL CHECK (assignment_policy='USER_DIRECTED_SOIL_SAMPLE_REALLOCATION_V1'),
    distance_m double precision NOT NULL CHECK (distance_m >= 0 AND distance_m < 'Infinity'::float8),
    reason text NOT NULL,
    migration_version varchar(100) NOT NULL,
    assigned_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (field_id,farm_id) REFERENCES public.tb_soil_field(id,farm_id),
    FOREIGN KEY (sample_point_id,farm_id) REFERENCES public.soil_primary_sample_source(sample_point_id,farm_id),
    CHECK (assignment_type<>'IN_FIELD_MEASURED' OR (original_containing_field_id IS NOT NULL AND original_containing_field_id=field_id))
);
COMMENT ON TABLE public.soil_field_primary_sample IS
 'Unique real-sample primary selection. Not an execution-ready sampling dataset. Source coordinates/measurements remain untouched.';
COMMENT ON TABLE public.soil_primary_sample_source IS
 'Original-source reconciliation. Unselected source rows remain UNASSIGNED_EVIDENCE. Unknown season/batch/moisture are explicitly null.';
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='smart_rice_app') THEN
    GRANT SELECT ON public.soil_primary_sample_source, public.soil_field_primary_sample TO smart_rice_app;
  END IF;
END $$;
