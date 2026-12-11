-- Full-area paddy-condition product registry contract.
--
-- Product WMS rows remain in tb_wms_service. Their other_params JSON carries
-- the versioned import/provenance contract. The partial index makes
-- (year, semanticKey) unique without affecting unrelated WMS records. The
-- indicatorKey fallback keeps already-verified 2024 registry rows compatible.

CREATE UNIQUE INDEX IF NOT EXISTS uq_wms_full_area_paddy_condition_product
ON public.tb_wms_service (
    ((other_params::jsonb ->> 'year')::integer),
    (COALESCE(other_params::jsonb ->> 'semanticKey', other_params::jsonb ->> 'indicatorKey'))
)
WHERE other_params IS NOT NULL
  AND other_params::jsonb ->> 'contract' = 'FULL_AREA_PADDY_CONDITION_V1';

COMMENT ON INDEX public.uq_wms_full_area_paddy_condition_product IS
'Unique business key (year, semantic_key) for FULL_AREA_PADDY_CONDITION_V1 products';
