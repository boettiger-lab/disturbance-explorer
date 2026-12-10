-- Burned ground by conservation status (2025 30x30 Conserved Areas
-- inventory, proportional GAP shares per res-10 cell).
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h10 FROM ({{FIRES}})),
w AS (
  SELECT h3_cell_area(b.h10, 'km^2') AS km2,
         COALESCE(w.w1 + w.w2, 0) AS w12, COALESCE(w.w3 + w.w4, 0) AS w34
  FROM b LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights/h0=*/data_0.parquet') w
    ON w.h0 = b.h0 AND w.h10 = b.h10
)
SELECT SUM(km2 * w12) / SUM(km2) AS frac_gap12,
       SUM(km2 * w34) / SUM(km2) AS frac_gap34,
       1 - SUM(km2 * (w12 + w34)) / SUM(km2) AS frac_none,
       SUM(km2 * w12) * 247.105 AS gap12_acres,
       SUM(km2 * w34) * 247.105 AS gap34_acres,
       SUM(km2 * (1 - w12 - w34)) * 247.105 AS none_acres,
       'Burned ground' AS label
FROM w
