WITH f AS MATERIALIZED ({{FIRES}})
SELECT CASE WHEN CAUSE IN (1, 17) THEN 'Natural (lightning)'
            WHEN CAUSE = 14 OR CAUSE IS NULL THEN 'Unknown'
            ELSE 'Human' END AS cause,
       COUNT(DISTINCT _cng_fid) AS n_fires,
       SUM(h3_cell_area(h10, 'km^2')) * 247.105 AS acres
FROM (SELECT DISTINCT _cng_fid, CAUSE, h0, h10 FROM f)
GROUP BY 1 ORDER BY acres DESC
