WITH f AS MATERIALIZED ({{FIRES}})
SELECT CAST(YEAR_ AS VARCHAR) AS year,
       COUNT(DISTINCT _cng_fid) AS n_fires,
       SUM(h3_cell_area(h10, 'km^2')) * 247.105 AS acres
FROM (SELECT DISTINCT YEAR_, _cng_fid, h0, h10 FROM f)
GROUP BY YEAR_ ORDER BY YEAR_
