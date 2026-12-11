-- Listed species whose ranges the fires reached, and how many of them the Service finds
-- threatened by fire, from the same rows as the table.
WITH s AS ({{LISTED_ROWS}})
SELECT COUNT(*) AS n_reached,
       COUNT(*) FILTER (WHERE fire_threat = 'Yes') AS n_fire_threat,
       COUNT(*) FILTER (WHERE fire_threat = 'Yes' AND frac_range_burned >= 0.10) AS n_fire_threat_10pct
FROM s
