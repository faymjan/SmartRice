-- Rename only the owner-confirmed primary Farm display copy. The stable
-- farm_code and every spatial/authorization relationship remain unchanged.
-- Forward-only and idempotent for existing as well as already-renamed rows.
BEGIN;

UPDATE public.busi_farm
SET farm_name='长江农场',
    location_name='上海市崇明区',
    update_time=CURRENT_TIMESTAMP,
    update_by='DISPLAY_COPY_20260911'
WHERE test_only=false
  AND (farm_code='GUANGMING_CHONGMING' OR farm_name IN ('光明农场', '长江农场'))
  AND (farm_name IS DISTINCT FROM '长江农场'
       OR location_name IS DISTINCT FROM '上海市崇明区');

-- Field business identifiers/codes and geometry remain untouched. Only the
-- legacy district wording embedded in the primary Farm's display names is
-- corrected, with the Farm relation preventing a global administrative rename.
UPDATE public.tb_soil_field f
SET name=replace(f.name, '光明区', '崇明区'),
    update_time=CURRENT_TIMESTAMP,
    update_by='DISPLAY_COPY_20260911'
FROM public.busi_farm farm
WHERE f.farm_id=farm.id
  AND farm.farm_code='GUANGMING_CHONGMING'
  AND f.name LIKE '%光明区%';

COMMIT;
