-- Census tracts the burned ground falls in, with CalEnviroScreen 5.0.
-- Population counts whole tracts touched by fire, not people inside
-- perimeters. A disadvantaged community here is a tract at or above the
-- 75th CalEnviroScreen percentile.
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h10 FROM ({{FIRES}})),
t AS (
  SELECT c.tract, ANY_VALUE(c.Population) AS pop, ANY_VALUE(c.CIscoreP) AS ces_pctl,
         ANY_VALUE(c.PopCharPctl) AS popchar_pctl,
         SUM(h3_cell_area(c.h10, 'km^2')) AS burned_km2
  FROM read_parquet('s3://public-calenviroscreen/calenviroscreen-5-0/ces5/hex/h0=*/data_0.parquet') c
  SEMI JOIN b ON c.h0 = b.h0 AND c.h10 = b.h10
  GROUP BY c.tract
)
SELECT COUNT(*) AS n_tracts,
       SUM(pop) AS pop_touched,
       COALESCE(SUM(pop) FILTER (WHERE ces_pctl >= 75), 0) AS pop_dac,
       COUNT(*) FILTER (WHERE ces_pctl >= 75) AS n_dac,
       SUM(burned_km2 * ces_pctl) / NULLIF(SUM(burned_km2) FILTER (WHERE ces_pctl IS NOT NULL), 0) AS ces_pctl_weighted,
       COALESCE(SUM(burned_km2) FILTER (WHERE ces_pctl >= 75), 0) / NULLIF(SUM(burned_km2), 0) AS frac_burned_in_dac
FROM t
