-- One row per (fire, res-10 cell) for the fires the report counts.
-- A fire subject is that fire alone; any other subject is every California
-- fire in the year window whose cells fall in the subject. A res-8 species
-- range (h10 null in its cells) matches on h8.
SELECT f._cng_fid, f.YEAR_, f.CAUSE, f.h0, f.h8, f.h10
FROM read_parquet('s3://public-fire/calfire-2025/firep/hex/h0=*/data_0.parquet') f
SEMI JOIN ({{CELLS}}) c
  ON f.h0 = c.h0 AND f.h8 = c.h8 AND (c.h10 IS NULL OR f.h10 = c.h10)
WHERE f.STATE = 'CA'
  AND (('{{KIND}}' = 'fire' AND f._cng_fid = TRY_CAST('{{ID}}' AS BIGINT))
    OR ('{{KIND}}' <> 'fire' AND f.YEAR_ BETWEEN {{YEARS_MIN}} AND {{YEARS_MAX}}))
