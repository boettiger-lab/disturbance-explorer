-- How the Service describes fire as a threat, for the listed species whose ranges the fires
-- reached. A species can have several directions.
WITH s AS ({{LISTED_ROWS}}),
d AS (SELECT unnest(string_split(directions, ', ')) AS direction FROM s WHERE fire_threat = 'Yes' AND directions <> '')
SELECT CASE direction WHEN 'more fire' THEN 'More fire' WHEN 'fire suppression' THEN 'Fire suppression'
                      WHEN 'post-fire effects' THEN 'Post-fire effects' WHEN 'fire management' THEN 'Fire management'
                      ELSE direction END AS direction,
       COUNT(*) AS n
FROM d GROUP BY 1 ORDER BY n DESC
