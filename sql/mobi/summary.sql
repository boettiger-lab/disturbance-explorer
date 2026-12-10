-- NatureServe MoBI richness on burned ground. MoBI is at resolution 8 and holds,
-- per cell, the most modeled imperiled species in any 990 m source pixel it
-- covers. Burned area is rolled up from resolution 10 to each resolution-8 cell,
-- and richness is averaged weighted by that burned area (counts are not additive).
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{FIRES}})),
b8 AS (SELECT h0, h8, SUM(h3_cell_area(h10, 'km^2')) AS km2 FROM b GROUP BY 1, 2),
m AS (
  SELECT r.h0, r.h8, MAX(r.species_richness)::DOUBLE AS v
  FROM read_parquet('s3://public-mobi/mobi-species-richness-all/hex/h0=*/data_0.parquet', hive_partitioning = true) r
  SEMI JOIN b8 USING (h0, h8)
  GROUP BY 1, 2
)
SELECT SUM(m.v * b8.km2) / SUM(b8.km2) AS mean_richness,
       MAX(m.v) AS max_richness,
       SUM(CASE WHEN m.v >= 8 THEN b8.km2 ELSE 0 END) / SUM(b8.km2) AS frac_top,
       SUM(CASE WHEN m.v >= 8 THEN b8.km2 ELSE 0 END) * 247.105 AS acres_top,
       SUM(b8.km2) / (SELECT SUM(km2) FROM b8) AS frac_mapped
FROM b8 JOIN m USING (h0, h8)
