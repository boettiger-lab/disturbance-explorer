-- Burned acres by NatureServe MoBI richness class (modeled imperiled species per cell).
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{FIRES}})),
b8 AS (SELECT h0, h8, SUM(h3_cell_area(h10, 'km^2')) AS km2 FROM b GROUP BY 1, 2),
m AS (
  SELECT r.h0, r.h8, MAX(r.species_richness)::DOUBLE AS v
  FROM read_parquet('s3://public-mobi/mobi-species-richness-all/hex/h0=*/data_0.parquet', hive_partitioning = true) r
  SEMI JOIN b8 USING (h0, h8)
  GROUP BY 1, 2
)
SELECT CASE WHEN v = 0 THEN 'None modeled'
            WHEN v <= 2 THEN '1–2 species'
            WHEN v <= 5 THEN '3–5 species'
            WHEN v <= 9 THEN '6–9 species'
            ELSE '10 or more' END AS richness,
       MIN(v) AS ord,
       SUM(b8.km2) * 247.105 AS acres
FROM b8 JOIN m USING (h0, h8)
GROUP BY 1
ORDER BY ord
