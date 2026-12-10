-- SWAP 2025 Species of Greatest Conservation Need whose ranges the fires
-- touched: how much of each range burned, and how much of the whole range
-- and of its burned part lies in 30x30 Conservation Areas (GAP 1-2).
-- Ranges are indexed at res 10 (small) or res 8 (large); each is measured
-- at its own resolution, and burned ground is rolled up to res 8 for the
-- large ones.
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{FIRES}})),
bw AS MATERIALIZED (
  SELECT b.h0, b.h8, b.h10, h3_cell_area(b.h10, 'km^2') AS km2, COALESCE(w.w1 + w.w2, 0) AS w12
  FROM b LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights/h0=*/data_0.parquet') w
    ON w.h0 = b.h0 AND w.h10 = b.h10
),
b8 AS (SELECT h0, h8, SUM(km2) AS km2, SUM(km2 * w12) AS km2_12 FROM bw GROUP BY h0, h8),
r AS MATERIALIZED (
  SELECT DISTINCT SWAP_Scientific AS sci, h0, h8, h10
  FROM read_parquet('s3://public-swap/california/swap-2025/sgcn-ranges/hex/h0=*/data_0.parquet')
  WHERE Range <> 'No Range'
),
touched AS (SELECT DISTINCT sci FROM r SEMI JOIN b8 ON r.h0 = b8.h0 AND r.h8 = b8.h8),
r10 AS (SELECT r.* FROM r SEMI JOIN touched USING (sci) WHERE r.h10 IS NOT NULL),
r8 AS (SELECT DISTINCT r.sci, r.h0, r.h8 FROM r SEMI JOIN touched USING (sci) WHERE r.h10 IS NULL),
per AS (
  SELECT r10.sci, SUM(h3_cell_area(r10.h10, 'km^2')) AS range_km2,
         SUM(COALESCE(bw.km2, 0)) AS burned_km2, SUM(COALESCE(bw.km2 * bw.w12, 0)) AS burned12_km2,
         SUM(h3_cell_area(r10.h10, 'km^2') * COALESCE(w.w1 + w.w2, 0)) AS range12_km2
  FROM r10
  LEFT JOIN bw ON bw.h0 = r10.h0 AND bw.h10 = r10.h10
  LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights/h0=*/data_0.parquet') w
    ON w.h0 = r10.h0 AND w.h10 = r10.h10
  GROUP BY r10.sci
  UNION ALL
  SELECT r8.sci, SUM(h3_cell_area(r8.h8, 'km^2')),
         SUM(COALESCE(b8.km2, 0)), SUM(COALESCE(b8.km2_12, 0)),
         SUM(h3_cell_area(r8.h8, 'km^2') * COALESCE(w.w1 + w.w2, 0))
  FROM r8
  LEFT JOIN b8 ON b8.h0 = r8.h0 AND b8.h8 = r8.h8
  LEFT JOIN read_parquet('s3://public-ca30x30/conserved-areas-terrestrial-2025/hex-weights-res8/h0=*/data_0.parquet') w
    ON w.h0 = r8.h0 AND w.h8 = r8.h8
  GROUP BY r8.sci
),
info AS (
  SELECT DISTINCT SWAP_Scientific AS sci, SWAP_Common AS common, TaxGroup AS taxon,
         CASE WHEN ListingStatus IS NULL OR ListingStatus = 'No listing status' THEN '' ELSE ListingStatus END AS listing
  FROM read_parquet('https://s3-west.nrp-nautilus.io/public-swap/california/swap-2025/sgcn-ranges.parquet')
)
SELECT i.common, p.sci AS scientific, i.taxon, i.listing,
       p.range_km2 * 247.105 AS range_acres,
       p.burned_km2 * 247.105 AS burned_acres,
       p.burned_km2 / NULLIF(p.range_km2, 0) AS frac_range_burned,
       p.range12_km2 / NULLIF(p.range_km2, 0) AS frac_range_gap12,
       1 - p.burned12_km2 / NULLIF(p.burned_km2, 0) AS frac_burned_unprotected
FROM per p JOIN info i USING (sci)
WHERE p.burned_km2 > 0
ORDER BY frac_range_burned DESC
