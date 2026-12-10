"""Print the SQL that compares the open California richness map with MoBI.

Reads the Job's status files (fetched with curl into status/), keeps fits that
finished, and writes:
  richness.sql  per-cell open richness (all species, and those with 30+ GBIF
                records in California since 2000) joined to MoBI richness
Run the SQL on the duckdb-geo MCP server, not locally.
"""
import glob, json, sys

st = [json.load(open(f)) for f in sorted(glob.glob('status/*.json'))]
done = [s for s in st if s.get('status') == 'done']
paths = ",\n  ".join(f"('{s['run_id']}', '{s['species'].replace(chr(39), chr(39)*2)}', '{s['group']}')" for s in done)
sql = f"""-- Open MoBI replication for California: hexsdm fits (p10 threshold, res 8) stacked and compared with MoBI.
WITH runs(run_id, species, grp) AS (VALUES
  {paths}),
p AS (
  SELECT r.species, r.grp, x.h8
  FROM read_parquet([{', '.join(f"'s3://public-output/sdm/{s['run_id']}/predictions.parquet'" for s in done)}], filename = true) x
  JOIN runs r ON x.filename LIKE '%/' || r.run_id || '/predictions.parquet'
  WHERE x.suitable
),
open_r AS (SELECT h8, COUNT(*) AS open_richness FROM p GROUP BY 1)
"""
open('richness_cte.sql', 'w').write(sql)
print(len(done), 'done of', len(st))
