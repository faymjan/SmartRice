-- Smart Rice farm scope and spatial authorization hardening.
-- Forward-only, idempotent, non-destructive. Existing rows are deliberately
-- left UNRESOLVED unless an authoritative relationship already exists.
BEGIN;

CREATE TABLE IF NOT EXISTS public.busi_farm (
    id bigint PRIMARY KEY,
    farm_code varchar(64) NOT NULL UNIQUE,
    farm_name varchar(128) NOT NULL,
    boundary_geom geometry(MultiPolygon, 4326),
    boundary_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED',
    boundary_version bigint NOT NULL DEFAULT 0,
    boundary_hash varchar(64),
    status varchar(16) NOT NULL DEFAULT 'ACTIVE',
    test_only boolean NOT NULL DEFAULT false,
    create_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    create_by varchar(255),
    update_by varchar(255),
    remark varchar(512),
    CONSTRAINT ck_busi_farm_boundary_status CHECK
      (boundary_status IN ('VALID','UNRESOLVED','INVALID')),
    CONSTRAINT ck_busi_farm_status CHECK (status IN ('ACTIVE','DISABLED'))
);

CREATE TABLE IF NOT EXISTS public.sys_user_farm (
    id bigint PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES public.sys_user(id),
    farm_id bigint NOT NULL REFERENCES public.busi_farm(id),
    authorization_role varchar(32) NOT NULL DEFAULT 'MEMBER',
    status varchar(16) NOT NULL DEFAULT 'ACTIVE',
    create_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    create_by varchar(255),
    remark varchar(512),
    CONSTRAINT uk_sys_user_farm UNIQUE (user_id, farm_id),
    CONSTRAINT ck_sys_user_farm_status CHECK (status IN ('ACTIVE','DISABLED'))
);

CREATE TABLE IF NOT EXISTS public.busi_farm_scope_audit (
    id bigint PRIMARY KEY,
    principal_id bigint,
    farm_id bigint,
    action varchar(64) NOT NULL,
    resource_type varchar(64),
    resource_id varchar(128),
    outcome varchar(16) NOT NULL,
    detail varchar(512),
    create_time timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE public.tb_soil_field ADD COLUMN IF NOT EXISTS farm_id bigint;
ALTER TABLE public.tb_soil_field ADD COLUMN IF NOT EXISTS scope_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED';

ALTER TABLE public.tb_planting_plan ADD COLUMN IF NOT EXISTS farm_id bigint;
ALTER TABLE public.tb_planting_plan ADD COLUMN IF NOT EXISTS scope_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED';
ALTER TABLE public.tb_planting_plan ADD COLUMN IF NOT EXISTS farm_scope_version bigint;
ALTER TABLE public.tb_planting_plan ADD COLUMN IF NOT EXISTS farm_scope_hash varchar(64);
ALTER TABLE public.tb_planting_plan ADD COLUMN IF NOT EXISTS owner_user_id bigint;

ALTER TABLE public.busi_prescription_task ADD COLUMN IF NOT EXISTS farm_id bigint;
ALTER TABLE public.busi_prescription_task ADD COLUMN IF NOT EXISTS scope_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED';
ALTER TABLE public.busi_prescription_task ADD COLUMN IF NOT EXISTS farm_scope_version bigint;
ALTER TABLE public.busi_prescription_task ADD COLUMN IF NOT EXISTS farm_scope_hash varchar(64);
ALTER TABLE public.busi_prescription_task ADD COLUMN IF NOT EXISTS owner_user_id bigint;

ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS farm_id bigint;
ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS scope_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED';
ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS footprint_geojson jsonb;
ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS source_crs varchar(64);
ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS scoped_storage_path varchar(1024);
ALTER TABLE public.busi_prescription_task_file ADD COLUMN IF NOT EXISTS scope_reason varchar(512);

ALTER TABLE public.tb_wms_service ADD COLUMN IF NOT EXISTS farm_id bigint;
ALTER TABLE public.tb_wms_service ADD COLUMN IF NOT EXISTS task_id bigint;
ALTER TABLE public.tb_wms_service ADD COLUMN IF NOT EXISTS scope_status varchar(32) NOT NULL DEFAULT 'UNRESOLVED';

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_soil_field_farm') THEN
    ALTER TABLE public.tb_soil_field ADD CONSTRAINT fk_soil_field_farm
      FOREIGN KEY (farm_id) REFERENCES public.busi_farm(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_busi_task_farm') THEN
    ALTER TABLE public.busi_prescription_task ADD CONSTRAINT fk_busi_task_farm
      FOREIGN KEY (farm_id) REFERENCES public.busi_farm(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_planting_plan_farm') THEN
    ALTER TABLE public.tb_planting_plan ADD CONSTRAINT fk_planting_plan_farm
      FOREIGN KEY (farm_id) REFERENCES public.busi_farm(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_planting_plan_owner') THEN
    ALTER TABLE public.tb_planting_plan ADD CONSTRAINT fk_planting_plan_owner
      FOREIGN KEY (owner_user_id) REFERENCES public.sys_user(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_busi_task_owner') THEN
    ALTER TABLE public.busi_prescription_task ADD CONSTRAINT fk_busi_task_owner
      FOREIGN KEY (owner_user_id) REFERENCES public.sys_user(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_busi_task_file_farm') THEN
    ALTER TABLE public.busi_prescription_task_file ADD CONSTRAINT fk_busi_task_file_farm
      FOREIGN KEY (farm_id) REFERENCES public.busi_farm(id) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='fk_wms_service_farm') THEN
    ALTER TABLE public.tb_wms_service ADD CONSTRAINT fk_wms_service_farm
      FOREIGN KEY (farm_id) REFERENCES public.busi_farm(id) NOT VALID;
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_sys_user_farm_user_active
  ON public.sys_user_farm(user_id, farm_id) WHERE status='ACTIVE';
CREATE INDEX IF NOT EXISTS idx_soil_field_farm ON public.tb_soil_field(farm_id, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_planting_plan_farm ON public.tb_planting_plan(farm_id, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_busi_task_farm ON public.busi_prescription_task(farm_id, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_busi_task_owner ON public.busi_prescription_task(owner_user_id, create_time DESC);
CREATE INDEX IF NOT EXISTS idx_busi_task_file_farm ON public.busi_prescription_task_file(farm_id, task_id);
CREATE INDEX IF NOT EXISTS idx_wms_service_farm ON public.tb_wms_service(farm_id, task_id);

COMMENT ON TABLE public.busi_farm IS 'Authoritative first-class Farm business/security boundary';
COMMENT ON COLUMN public.busi_farm.boundary_geom IS 'Authoritative EPSG:4326 MultiPolygon; never inferred from Field union';
COMMENT ON COLUMN public.busi_farm.boundary_hash IS 'Deterministic EWKB hash used for task TOCTOU revalidation';
COMMENT ON COLUMN public.tb_soil_field.scope_status IS 'VALID or UNRESOLVED; unresolved rows fail closed in product APIs';
COMMENT ON COLUMN public.busi_prescription_task.farm_scope_hash IS 'Farm boundary hash captured before algorithm invocation';
COMMENT ON COLUMN public.busi_prescription_task_file.scoped_storage_path IS 'Authorized WITHIN or explicitly clipped derivative; algorithm must not use raw partial/outside source';

COMMIT;
