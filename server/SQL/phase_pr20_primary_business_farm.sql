-- PR #20: configure the owner-confirmed primary business Farm without inventing
-- a Farm polygon. This script is forward-only, idempotent and non-destructive.
BEGIN;

ALTER TABLE public.busi_farm
  ADD COLUMN IF NOT EXISTS location_name varchar(128),
  ADD COLUMN IF NOT EXISTS identity_source varchar(128);

ALTER TABLE public.tb_soil_field
  ADD COLUMN IF NOT EXISTS farm_association_source varchar(128);

ALTER TABLE public.tb_planting_plan
  ADD COLUMN IF NOT EXISTS farm_association_source varchar(128);

-- The business identity is authoritative by owner-confirmed project context.
-- Its precise spatial boundary is deliberately NULL/UNRESOLVED.
INSERT INTO public.busi_farm(
  id, farm_code, farm_name, location_name, identity_source,
  boundary_geom, boundary_status, boundary_version, boundary_hash,
  status, test_only, create_time, update_time, create_by, remark
)
SELECT
  2100812920000000001,
  'GUANGMING_CHONGMING',
  '长江农场',
  '上海市崇明区',
  'OWNER_CONFIRMED_PROJECT_CONTEXT',
  NULL,
  'UNRESOLVED',
  0,
  NULL,
  'ACTIVE',
  false,
  CURRENT_TIMESTAMP,
  CURRENT_TIMESTAMP,
  'PR20_OWNER_CONFIRMATION',
  '业务对象已确认；空间边界待权威数据完善'
WHERE NOT EXISTS (
  SELECT 1 FROM public.busi_farm
  WHERE farm_code='GUANGMING_CHONGMING'
     OR (farm_name IN ('光明农场', '长江农场') AND test_only=false)
);

-- Reuse an existing formal primary-Farm row if a prior environment already
-- has one. The stable legacy farm_code is intentionally retained; only the
-- user-facing name/location copy changes. Never fabricate boundary columns.
UPDATE public.busi_farm
SET farm_name='长江农场',
    location_name='上海市崇明区',
    identity_source=COALESCE(identity_source, 'OWNER_CONFIRMED_PROJECT_CONTEXT'),
    status='ACTIVE',
    update_time=CURRENT_TIMESTAMP,
    update_by='PR20_OWNER_CONFIRMATION'
WHERE test_only=false
  AND (farm_code='GUANGMING_CHONGMING' OR farm_name IN ('光明农场', '长江农场'));

-- Farm authorization remains explicit. Active administrators receive an
-- auditable owner grant; ordinary users are not implicitly granted access.
WITH primary_farm AS (
  SELECT id FROM public.busi_farm
  WHERE test_only=false
    AND (farm_code='GUANGMING_CHONGMING' OR farm_name IN ('光明农场', '长江农场'))
  ORDER BY CASE WHEN farm_code='GUANGMING_CHONGMING' THEN 0 ELSE 1 END, id
  LIMIT 1
), administrators AS (
  SELECT id FROM public.sys_user WHERE user_role='ADMIN' AND status='1'
)
INSERT INTO public.sys_user_farm(
  id, user_id, farm_id, authorization_role, status, create_time, create_by, remark
)
SELECT
  abs(hashtextextended(a.id::text || ':GUANGMING_CHONGMING', 0)),
  a.id,
  g.id,
  'OWNER',
  'ACTIVE',
  CURRENT_TIMESTAMP,
  'PR20_OWNER_CONFIRMATION',
  'Primary business Farm authorization'
FROM administrators a CROSS JOIN primary_farm g
ON CONFLICT (user_id, farm_id) DO UPDATE
SET authorization_role='OWNER', status='ACTIVE';

-- Owner confirmation applies only to formal project Fields. Invalid geometry
-- rows remain invalid; associating business identity does not repair geometry.
WITH primary_farm AS (
  SELECT id FROM public.busi_farm
  WHERE test_only=false
    AND (farm_code='GUANGMING_CHONGMING' OR farm_name IN ('光明农场', '长江农场'))
  ORDER BY CASE WHEN farm_code='GUANGMING_CHONGMING' THEN 0 ELSE 1 END, id
  LIMIT 1
)
UPDATE public.tb_soil_field f
SET farm_id=g.id,
    farm_association_source='OWNER_CONFIRMED_PROJECT_DATASET',
    update_time=CURRENT_TIMESTAMP,
    update_by='PR20_OWNER_CONFIRMATION'
FROM primary_farm g
WHERE f.farm_id IS NULL
  AND f.test_only=false
  AND f.test_run_id IS NULL;

-- A formal Plan is associated only through its already-associated formal
-- Field relation. Explicit QA/TEST_ONLY markers and legacy plans without a
-- provable Field relation remain unassigned.
WITH primary_farm AS (
  SELECT id FROM public.busi_farm
  WHERE test_only=false
    AND (farm_code='GUANGMING_CHONGMING' OR farm_name IN ('光明农场', '长江农场'))
  ORDER BY CASE WHEN farm_code='GUANGMING_CHONGMING' THEN 0 ELSE 1 END, id
  LIMIT 1
)
UPDATE public.tb_planting_plan p
SET farm_id=g.id,
    farm_association_source='OWNER_CONFIRMED_PROJECT_DATASET',
    update_time=CURRENT_TIMESTAMP,
    update_by='PR20_OWNER_CONFIRMATION'
FROM primary_farm g
WHERE p.farm_id IS NULL
  AND p.test_only=false
  AND p.test_run_id IS NULL
  AND COALESCE(p.plan_name, '') !~* '(TEST_ONLY|PR19|PR20|QA)'
  AND EXISTS (
    SELECT 1
    FROM public.tb_planting_plan_field pf
    JOIN public.tb_soil_field f ON f.id=pf.field_id
    WHERE pf.plan_id=p.id
      AND f.farm_id=g.id
      AND f.test_only=false
  )
  AND NOT EXISTS (
    SELECT 1
    FROM public.tb_planting_plan_field pf
    LEFT JOIN public.tb_soil_field f ON f.id=pf.field_id
    WHERE pf.plan_id=p.id
      AND (f.id IS NULL OR f.test_only=true OR f.farm_id IS DISTINCT FROM g.id)
  );

COMMIT;
