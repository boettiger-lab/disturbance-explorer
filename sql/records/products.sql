-- What each wildfire product in the Commons records for the same fires:
-- events in the same years whose footprint or point of origin falls on the
-- burned ground.
WITH f AS MATERIALIZED ({{FIRES}}),
b AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM f),
b8 AS (SELECT DISTINCT h0, h8 FROM b),
yrs AS (SELECT MIN(YEAR_) AS lo, MAX(YEAR_) AS hi FROM f),
mtbs AS (
  SELECT COUNT(DISTINCT Event_ID) AS n
  FROM read_parquet('s3://public-fire/mtbs-perimeters-1984-2024/hex/h0=*/data_0.parquet') m
  SEMI JOIN b ON m.h0 = b.h0 AND m.h10 = b.h10
  WHERE year(m.Ig_Date) BETWEEN (SELECT lo FROM yrs) AND (SELECT hi FROM yrs)
),
fired AS (
  SELECT COUNT(DISTINCT id) AS n
  FROM read_parquet('s3://public-fire/fired-events-2001-2021/hex/h0=*/data_0.parquet') e
  SEMI JOIN b8 ON e.h0 = b8.h0 AND e.h8 = b8.h8
  WHERE e.ig_year BETWEEN (SELECT lo FROM yrs) AND (SELECT hi FROM yrs)
),
fod AS (
  SELECT COUNT(DISTINCT FOD_ID) AS n,
         COUNT(DISTINCT FOD_ID) FILTER (WHERE NWCG_CAUSE_CLASSIFICATION = 'Human') AS n_human
  FROM read_parquet('s3://public-fire/fpa-fod-1992-2024/hex/h0=*/data_0.parquet') o
  SEMI JOIN b ON o.h0 = b.h0 AND o.h10 = b.h10
  WHERE o.FIRE_YEAR BETWEEN (SELECT lo FROM yrs) AND (SELECT hi FROM yrs)
),
ics AS (
  SELECT COUNT(DISTINCT INCIDENT_ID) AS n, SUM(STR_DESTROYED_TOTAL) AS destroyed,
         SUM(FATALITIES) AS fatalities, MAX(PEAK_EVACUATIONS) AS peak_evac
  FROM (SELECT DISTINCT INCIDENT_ID, STR_DESTROYED_TOTAL, FATALITIES, PEAK_EVACUATIONS
        FROM read_parquet('s3://public-fire/ics-209-plus-1999-2020/wf-incidents/hex/h0=*/data_0.parquet') i
        SEMI JOIN b8 ON i.h0 = b8.h0 AND i.h8 = b8.h8
        WHERE i.START_YEAR BETWEEN (SELECT lo FROM yrs) AND (SELECT hi FROM yrs))
)
SELECT 'CAL FIRE FRAP perimeters' AS product, '1878–2025' AS years, (SELECT COUNT(DISTINCT _cng_fid) FROM f) AS records,
       'Fire perimeters; the fires this report counts' AS what
UNION ALL SELECT 'MTBS perimeters', '1984–2024', (SELECT n FROM mtbs), 'Fires ≥ 1,000 acres mapped from Landsat, with burn severity'
UNION ALL SELECT 'FIRED events', '2001–2021', (SELECT n FROM fired), 'Daily MODIS burned-area events, with spread rate and duration'
UNION ALL SELECT 'FPA-FOD ignitions', '1992–2024', (SELECT n FROM fod), 'Reported ignitions on the burned ground; ' || (SELECT n_human FROM fod) || ' human-caused'
UNION ALL SELECT 'ICS-209-PLUS incidents', '1999–2020', (SELECT n FROM ics),
       'Incident reports: ' || CAST(COALESCE((SELECT destroyed FROM ics), 0) AS BIGINT) || ' structures destroyed, ' || CAST(COALESCE((SELECT fatalities FROM ics), 0) AS BIGINT) || ' fatalities, peak evacuation ' || CAST(COALESCE((SELECT peak_evac FROM ics), 0) AS BIGINT)
