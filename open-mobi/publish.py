"""Copy the open MoBI fits from scratch to s3://public-mobi/open-mobi-ca/ and build
the stacked richness layer. Runs in-cluster with the `aws` Secret.

  runs/<run_id>/...           each finished hexsdm run (predictions, range, summary)
  status/<index>.json         one per species, done or failed, with the reason
  species.parquet             one row per species: group, status, run_id, records, CV AUC, threshold
  richness/hex/h0=*/data_0.parquet
                              per H3 res-8 cell: richness (species whose p10 range covers it),
                              richness_30 (only fits with 30 or more occupied cells), h0-h8
"""
import json, os
import boto3, duckdb

EP = os.environ.get("S3_ENDPOINT", "rook-ceph-rgw-nautiluss3.rook")
SRC_B, SRC_P = "public-output", "sdm"
DST_B, DST_P = "public-mobi", "open-mobi-ca"
s3 = boto3.client("s3", endpoint_url=f"http://{EP}")

def keys(bucket, prefix):
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        for o in page.get("Contents", []):
            yield o["Key"]

status = []
for k in keys(SRC_B, f"{SRC_P}/open-mobi-ca/status/"):
    status.append(json.loads(s3.get_object(Bucket=SRC_B, Key=k)["Body"].read()))
    s3.copy_object(Bucket=DST_B, Key=f"{DST_P}/status/{k.rsplit('/', 1)[1]}",
                   CopySource={"Bucket": SRC_B, "Key": k})
done = [s for s in status if s.get("status") == "done"]
n = 0
for s in done:
    for k in keys(SRC_B, f"{SRC_P}/{s['run_id']}/"):
        s3.copy_object(Bucket=DST_B, Key=f"{DST_P}/runs/{k[len(SRC_P) + 1:]}",
                       CopySource={"Bucket": SRC_B, "Key": k})
        n += 1
print(f"{len(status)} status files, {len(done)} done, {n} run files copied", flush=True)

con = duckdb.connect()
con.sql("INSTALL httpfs; LOAD httpfs; INSTALL h3 FROM community; LOAD h3;")
con.sql(f"""CREATE SECRET w (TYPE s3, KEY_ID '{os.environ["AWS_ACCESS_KEY_ID"]}',
            SECRET '{os.environ["AWS_SECRET_ACCESS_KEY"]}', ENDPOINT '{EP}', URL_STYLE 'path', USE_SSL false)""")
rows = [{"species": s["species"], "group": s["group"], "status": s["status"], "run_id": s["run_id"],
         "error": s.get("error"),
         "occupied_h8_cells": (s.get("occurrences") or {}).get("occupied_h8_cells"),
         "gbif_records": (s.get("occurrences") or {}).get("records"),
         "gbif_records_dropped_uncertainty": (s.get("occurrences") or {}).get("dropped_by_uncertainty_filter"),
         "cv_auc": ((s.get("cv_metrics") or {}).get("ensemble") or {}).get("auc"),
         "cv_boyce": ((s.get("cv_metrics") or {}).get("ensemble") or {}).get("boyce"),
         "threshold": (s.get("threshold") or {}).get("value"),
         "suitable_area_km2": s.get("suitable_area_km2"), "seconds": s.get("seconds")} for s in status]
with open("/tmp/species.json", "w") as f:
    json.dump(rows, f)
con.sql("CREATE TABLE sp AS SELECT * FROM read_json('/tmp/species.json')")
con.sql(f"COPY sp TO 's3://{DST_B}/{DST_P}/species.parquet' (FORMAT parquet)")

paths = [f"s3://{DST_B}/{DST_P}/runs/{s['run_id']}/predictions.parquet" for s in done]
con.sql(f"""COPY (
  WITH p AS (
    SELECT x.h8, sp.occupied_h8_cells >= 30 AS well
    FROM read_parquet({paths!r}, filename = true) x
    JOIN sp ON x.filename = 's3://{DST_B}/{DST_P}/runs/' || sp.run_id || '/predictions.parquet'
    WHERE x.suitable)
  SELECT h8::UBIGINT AS h8, COUNT(*)::INTEGER AS richness, COUNT(*) FILTER (WHERE well)::INTEGER AS richness_30,
         h3_cell_to_parent(h8, 7)::UBIGINT AS h7, h3_cell_to_parent(h8, 6)::UBIGINT AS h6,
         h3_cell_to_parent(h8, 5)::UBIGINT AS h5, h3_cell_to_parent(h8, 0)::UBIGINT AS h0
  FROM p GROUP BY h8
) TO 's3://{DST_B}/{DST_P}/richness/hex' (FORMAT parquet, PARTITION_BY (h0), FILENAME_PATTERN 'data_{{i}}', OVERWRITE_OR_IGNORE)""")
print(con.sql(f"SELECT COUNT(*) cells, MAX(richness) mx, AVG(richness) mean FROM read_parquet('s3://{DST_B}/{DST_P}/richness/hex/h0=*/*.parquet')").fetchall(), flush=True)
