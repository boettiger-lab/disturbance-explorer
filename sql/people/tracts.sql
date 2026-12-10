WITH b AS MATERIALIZED (SELECT DISTINCT h0, h10 FROM ({{FIRES}})),
t AS (
  SELECT c.tract, ANY_VALUE(c.ApproxLoc) || ', ' || ANY_VALUE(c.county) AS place,
         ANY_VALUE(c.Population) AS population, round(ANY_VALUE(c.CIscoreP)) AS ces_pctl,
         SUM(h3_cell_area(c.h10, 'km^2')) * 247.105 AS burned_acres
  FROM read_parquet('s3://public-calenviroscreen/calenviroscreen-5-0/ces5/hex/h0=*/data_0.parquet') c
  SEMI JOIN b ON c.h0 = b.h0 AND c.h10 = b.h10
  GROUP BY c.tract
)
SELECT place, tract, population, ces_pctl, burned_acres
FROM t ORDER BY population * ces_pctl DESC NULLS LAST LIMIT 12
