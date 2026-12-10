SELECT array_to_string(list_transform(string_split(lower(FIRE_NAME), ' '), w -> upper(w[1]) || w[2:]), ' ') AS fire, YEAR_ AS year, strftime(ALARM_DATE, '%B %-d, %Y') AS alarm,
       strftime(CONT_DATE, '%B %-d, %Y') AS contained,
       printf('%,.0f', GIS_ACRES) AS acres, AGENCY AS agency,
       COALESCE(NULLIF(COMPLEX_NAME, ''), '—') AS complex,
       CASE CAUSE WHEN 1 THEN 'Lightning' WHEN 2 THEN 'Equipment use' WHEN 3 THEN 'Smoking' WHEN 4 THEN 'Campfire'
         WHEN 5 THEN 'Debris' WHEN 6 THEN 'Railroad' WHEN 7 THEN 'Arson' WHEN 8 THEN 'Playing with fire'
         WHEN 9 THEN 'Miscellaneous' WHEN 10 THEN 'Vehicle' WHEN 11 THEN 'Electrical power'
         WHEN 12 THEN 'Firefighter training' WHEN 13 THEN 'Non-firefighter training' WHEN 15 THEN 'Structure'
         WHEN 16 THEN 'Aircraft' WHEN 17 THEN 'Volcanic' WHEN 18 THEN 'Escaped prescribed burn'
         WHEN 19 THEN 'Illegal alien campfire' ELSE 'Unknown' END AS cause
FROM read_parquet('https://s3-west.nrp-nautilus.io/public-fire/calfire-2025/firep.parquet')
WHERE _cng_fid = TRY_CAST('{{ID}}' AS BIGINT)
