-- Deterministic Farm-scope reconciliation for legacy Smart Rice rows.
--
-- Default is DRY RUN. To apply the exact computed plan explicitly, set the
-- transaction/session setting first:
--   SET smart_rice.reconcile_apply = 'true';
-- then execute this file in the same database session.
--
-- Preconditions:
--   * Authoritative Farm rows already exist in busi_farm.
--   * Every eligible boundary is VALID, active, non-test-only EPSG:4326 data.
--   * This script never infers a Farm from a name, code prefix, field union,
--     buffer, or deployment default.
--   * A row is changed only when the evidence identifies exactly one Farm.

BEGIN;

CREATE TEMP TABLE reconcile_eligible_farm ON COMMIT DROP AS
SELECT id, boundary_geom, boundary_version, boundary_hash
FROM public.busi_farm
WHERE status = 'ACTIVE'
  AND test_only = false
  AND boundary_status = 'VALID'
  AND boundary_geom IS NOT NULL
  AND ST_SRID(boundary_geom) = 4326
  AND ST_IsValid(boundary_geom);

-- A legacy Field is eligible only when its valid EPSG:4326 geometry is fully
-- covered by exactly one authoritative Farm boundary.
CREATE TEMP TABLE reconcile_field_plan ON COMMIT DROP AS
SELECT sf.id AS field_id, min(f.id) AS farm_id,
       'UNIQUE_SPATIAL_CONTAINMENT'::text AS evidence
FROM public.tb_soil_field sf
JOIN reconcile_eligible_farm f ON ST_Covers(f.boundary_geom, sf.geom)
WHERE sf.farm_id IS NULL
  AND sf.scope_status = 'UNRESOLVED'
  AND sf.geom IS NOT NULL
  AND ST_SRID(sf.geom) = 4326
  AND ST_IsValid(sf.geom)
GROUP BY sf.id
HAVING count(DISTINCT f.id) = 1;

-- A Plan inherits scope only when it has at least one Field and every related
-- Field is already resolved (or is in this deterministic Field plan) to the
-- same one Farm.
CREATE TEMP TABLE reconcile_plan_plan ON COMMIT DROP AS
WITH resolved_field AS (
  SELECT id AS field_id, farm_id
  FROM public.tb_soil_field
  WHERE farm_id IS NOT NULL AND scope_status = 'VALID'
  UNION ALL
  SELECT field_id, farm_id FROM reconcile_field_plan
), evidence AS (
  SELECT p.id AS plan_id,
         min(rf.farm_id) AS farm_id,
         count(pf.field_id) AS relation_count,
         count(rf.field_id) AS resolved_count,
         count(DISTINCT rf.farm_id) AS farm_count
  FROM public.tb_planting_plan p
  JOIN public.tb_planting_plan_field pf ON pf.plan_id = p.id
  LEFT JOIN resolved_field rf ON rf.field_id = pf.field_id
  WHERE p.farm_id IS NULL AND p.scope_status = 'UNRESOLVED'
  GROUP BY p.id
)
SELECT plan_id, farm_id, 'ALL_FIELDS_SAME_FARM'::text AS evidence
FROM evidence
WHERE relation_count > 0
  AND relation_count = resolved_count
  AND farm_count = 1;

-- A Task first inherits from all related Fields when they unanimously resolve
-- to one Farm. Tasks without Field relations may use unique AOI containment.
CREATE TEMP TABLE reconcile_task_field_plan ON COMMIT DROP AS
WITH resolved_field AS (
  SELECT id AS field_id, farm_id
  FROM public.tb_soil_field
  WHERE farm_id IS NOT NULL AND scope_status = 'VALID'
  UNION ALL
  SELECT field_id, farm_id FROM reconcile_field_plan
), evidence AS (
  SELECT t.id AS task_id,
         min(rf.farm_id) AS farm_id,
         count(tf.field_id) AS relation_count,
         count(rf.field_id) AS resolved_count,
         count(DISTINCT rf.farm_id) AS farm_count
  FROM public.busi_prescription_task t
  JOIN public.busi_prescription_task_field tf ON tf.task_id = t.id
  LEFT JOIN resolved_field rf ON rf.field_id = tf.field_id
  WHERE t.farm_id IS NULL AND t.scope_status = 'UNRESOLVED'
  GROUP BY t.id
)
SELECT task_id, farm_id, 'ALL_FIELDS_SAME_FARM'::text AS evidence
FROM evidence
WHERE relation_count > 0
  AND relation_count = resolved_count
  AND farm_count = 1;

CREATE TEMP TABLE reconcile_task_aoi_plan ON COMMIT DROP AS
SELECT t.id AS task_id, min(f.id) AS farm_id,
       'UNIQUE_AOI_SPATIAL_CONTAINMENT'::text AS evidence
FROM public.busi_prescription_task t
JOIN reconcile_eligible_farm f ON ST_Covers(f.boundary_geom, t.aoi_geom)
WHERE t.farm_id IS NULL
  AND t.scope_status = 'UNRESOLVED'
  AND t.aoi_geom IS NOT NULL
  AND ST_SRID(t.aoi_geom) = 4326
  AND ST_IsValid(t.aoi_geom)
  AND NOT EXISTS (
    SELECT 1 FROM public.busi_prescription_task_field tf WHERE tf.task_id = t.id
  )
GROUP BY t.id
HAVING count(DISTINCT f.id) = 1;

CREATE TEMP TABLE reconcile_task_plan ON COMMIT DROP AS
SELECT * FROM reconcile_task_field_plan
UNION ALL
SELECT a.* FROM reconcile_task_aoi_plan a
WHERE NOT EXISTS (
  SELECT 1 FROM reconcile_task_field_plan f WHERE f.task_id = a.task_id
);

-- A Task File inherits only the authoritative Farm identity of its parent.
-- Its raster eligibility remains UNRESOLVED until the existing raster scope
-- classifier records WITHIN or CLIPPED; this script never weakens that gate.
CREATE TEMP TABLE reconcile_file_plan ON COMMIT DROP AS
WITH resolved_task AS (
  SELECT id AS task_id, farm_id
  FROM public.busi_prescription_task
  WHERE farm_id IS NOT NULL AND scope_status = 'VALID'
  UNION ALL
  SELECT task_id, farm_id FROM reconcile_task_plan
)
SELECT tf.id AS task_file_id, rt.farm_id,
       'PARENT_TASK_FARM'::text AS evidence
FROM public.busi_prescription_task_file tf
JOIN resolved_task rt ON rt.task_id = tf.task_id
WHERE tf.farm_id IS NULL;

SELECT 'FIELDS' AS entity, count(*) AS planned FROM reconcile_field_plan
UNION ALL SELECT 'PLANS', count(*) FROM reconcile_plan_plan
UNION ALL SELECT 'TASKS', count(*) FROM reconcile_task_plan
UNION ALL SELECT 'TASK_FILES', count(*) FROM reconcile_file_plan;

UPDATE public.tb_soil_field sf
SET farm_id = p.farm_id, scope_status = 'VALID', update_time = CURRENT_TIMESTAMP
FROM reconcile_field_plan p
WHERE sf.id = p.field_id AND sf.farm_id IS NULL AND sf.scope_status = 'UNRESOLVED'
  AND coalesce(current_setting('smart_rice.reconcile_apply', true), 'false') = 'true';

UPDATE public.tb_planting_plan pp
SET farm_id = p.farm_id,
    scope_status = 'VALID',
    farm_scope_version = f.boundary_version,
    farm_scope_hash = f.boundary_hash,
    update_time = CURRENT_TIMESTAMP
FROM reconcile_plan_plan p
JOIN reconcile_eligible_farm f ON f.id = p.farm_id
WHERE pp.id = p.plan_id AND pp.farm_id IS NULL AND pp.scope_status = 'UNRESOLVED'
  AND coalesce(current_setting('smart_rice.reconcile_apply', true), 'false') = 'true';

UPDATE public.busi_prescription_task t
SET farm_id = p.farm_id,
    scope_status = 'VALID',
    farm_scope_version = f.boundary_version,
    farm_scope_hash = f.boundary_hash,
    update_time = CURRENT_TIMESTAMP
FROM reconcile_task_plan p
JOIN reconcile_eligible_farm f ON f.id = p.farm_id
WHERE t.id = p.task_id AND t.farm_id IS NULL AND t.scope_status = 'UNRESOLVED'
  AND coalesce(current_setting('smart_rice.reconcile_apply', true), 'false') = 'true';

UPDATE public.busi_prescription_task_file tf
SET farm_id = p.farm_id,
    scope_reason = concat_ws('; ', nullif(tf.scope_reason, ''),
      'Farm inherited deterministically from resolved parent task; raster scope remains fail-closed'),
    update_time = CURRENT_TIMESTAMP
FROM reconcile_file_plan p
WHERE tf.id = p.task_file_id AND tf.farm_id IS NULL
  AND coalesce(current_setting('smart_rice.reconcile_apply', true), 'false') = 'true';

COMMIT;
