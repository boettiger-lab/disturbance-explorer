-- The range's size, its share in 30x30 (GAP 1-2), and the share that has
-- burned at least once since 1950 and since 2015.
WITH c AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{CELLS}})),
c10 AS (SELECT h0, h10 FROM c WHERE h10 IS NOT NULL),
c8 AS (SELECT DISTINCT h0, h8 FROM c WHERE h10 IS NULL),
fire AS MATERIALIZED (
  SELECT f.h0, f.h8, f.h10, MAX(f.YEAR_) AS last_year
  FROM read_parquet('s3://public-fire/calfire-2025/firep/hex/h0=*/data_0.parquet') f
  SEMI JOIN c ON f.h0 = c.h0 AND f.h8 = c.h8 AND (c.h10 IS NULL OR f.h10 = c.h10)
  WHERE f.STATE = 'CA' AND f.YEAR_ >= 1950
  GROUP BY ALL
),
fire8 AS (SELECT h0, h8, SUM(h3_cell_area(h10, 'km^2')) AS km2,
                 SUM(h3_cell_area(h10, 'km^2')) FILTER (WHERE last_year >= 2015) AS km2_recent
          FROM fire GROUP BY h0, h8),
a AS (
  SELECT h3_cell_area(c10.h10, 'km^2') AS km2, COALESCE(w.w1 + w.w2, 0) AS w12,
         CASE WHEN fr.h10 IS NULL THEN 0 ELSE 1 END AS burned,
         CASE WHEN fr.last_year >= 2015 THEN 1 ELSE 0 END AS recent
  FROM c10
  LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights/h0=*/data_0.parquet') w ON w.h0 = c10.h0 AND w.h10 = c10.h10
  LEFT JOIN fire fr ON fr.h0 = c10.h0 AND fr.h10 = c10.h10
  UNION ALL
  SELECT h3_cell_area(c8.h8, 'km^2'), COALESCE(w.w1 + w.w2, 0),
         LEAST(COALESCE(f8.km2, 0) / h3_cell_area(c8.h8, 'km^2'), 1),
         LEAST(COALESCE(f8.km2_recent, 0) / h3_cell_area(c8.h8, 'km^2'), 1)
  FROM c8
  LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights-res8/h0=*/data_0.parquet') w ON w.h0 = c8.h0 AND w.h8 = c8.h8
  LEFT JOIN fire8 f8 ON f8.h0 = c8.h0 AND f8.h8 = c8.h8
)
SELECT SUM(km2) * 247.105 AS range_acres,
       SUM(km2 * w12) / SUM(km2) AS frac_gap12,
       SUM(km2 * burned) / SUM(km2) AS frac_burned_since_1950,
       SUM(km2 * recent) / SUM(km2) AS frac_burned_since_2015
FROM a
