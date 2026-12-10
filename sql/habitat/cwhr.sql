-- CWHR wildlife-habitat types on burned ground, by exact areal fraction.
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h10 FROM ({{FIRES}})),
names AS ({{CWHR_NAMES}})
SELECT n.habitat, c.whrnum,
       SUM(c.frac * h3_cell_area(c.h10, 'km^2')) * 247.105 AS acres,
       SUM(c.frac * h3_cell_area(c.h10, 'km^2')) / SUM(SUM(c.frac * h3_cell_area(c.h10, 'km^2'))) OVER () AS frac_of_burned
FROM read_parquet('s3://public-ca30x30/cwhr/hex-fractions/h0=*/data_0.parquet') c
SEMI JOIN b ON c.h0 = b.h0 AND c.h10 = b.h10
JOIN names n ON n.whrnum = c.whrnum
WHERE c.whrnum > 0
GROUP BY ALL
ORDER BY acres DESC
