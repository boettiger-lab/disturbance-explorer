WITH s AS ({{SGCN_ROWS}})
SELECT COUNT(*) AS n_touched,
       COUNT(*) FILTER (WHERE frac_range_burned >= 0.10) AS n_10pct,
       COUNT(*) FILTER (WHERE frac_range_burned >= 0.10 AND listing <> '') AS n_listed_10pct
FROM s
