-- The fires with the most burned ground inside the subject.
WITH f AS MATERIALIZED ({{FIRES}}),
inside AS (SELECT _cng_fid, SUM(h3_cell_area(h10, 'km^2')) * 247.105 AS acres_inside
           FROM (SELECT DISTINCT _cng_fid, h0, h10 FROM f) GROUP BY _cng_fid)
SELECT array_to_string(list_transform(string_split(lower(p.FIRE_NAME), ' '), w -> upper(w[1]) || w[2:]), ' ') AS fire, CAST(p.YEAR_ AS VARCHAR) AS year,
       CASE WHEN p.CAUSE IN (1, 17) THEN 'Natural' WHEN p.CAUSE = 14 OR p.CAUSE IS NULL THEN 'Unknown' ELSE 'Human' END AS cause,
       p.GIS_ACRES AS fire_acres, i.acres_inside
FROM inside i
JOIN read_parquet('https://s3-west.nrp-nautilus.io/public-fire/calfire-2025/firep.parquet') p USING (_cng_fid)
ORDER BY i.acres_inside DESC
LIMIT 15
