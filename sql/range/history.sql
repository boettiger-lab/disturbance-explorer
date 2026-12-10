-- Fire history of a species' range: acres of the range burned in each
-- decade, every California fire since 1950, whatever the year window.
WITH c AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{CELLS}})),
f AS (
  SELECT DISTINCT f.YEAR_, f.h0, f.h10
  FROM read_parquet('s3://public-fire/calfire-2025/firep/hex/h0=*/data_0.parquet') f
  SEMI JOIN c ON f.h0 = c.h0 AND f.h8 = c.h8 AND (c.h10 IS NULL OR f.h10 = c.h10)
  WHERE f.STATE = 'CA' AND f.YEAR_ >= 1950
)
SELECT printf('%ds', (YEAR_ // 10) * 10) AS decade,
       SUM(h3_cell_area(h10, 'km^2')) * 247.105 AS acres
FROM f GROUP BY 1 ORDER BY 1
