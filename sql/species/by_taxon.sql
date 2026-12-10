-- How many SGCN of each taxonomic group lost 10% or more of their range to
-- fire in the window, from the same per-species numbers as the table.
WITH s AS ({{SGCN_ROWS}})
SELECT taxon,
       COUNT(*) AS n_touched,
       COUNT(*) FILTER (WHERE frac_range_burned >= 0.10) AS n_10pct,
       COUNT(*) FILTER (WHERE frac_range_burned >= 0.25) AS n_25pct
FROM s GROUP BY taxon ORDER BY n_touched DESC
