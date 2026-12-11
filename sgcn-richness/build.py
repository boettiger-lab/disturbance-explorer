"""Build SGCN range richness for California from the SWAP 2025 SGCN range hex and publish
it to s3://public-swap/california/swap-2025/sgcn-richness/. Runs in-cluster in the
ghcr.io/boettiger-lab/datasets image with the `aws` Secret (see job.yaml).

  sgcn-richness/hex/h0=*/data_0.parquet   one row per H3 res-8 cell: richness and its parts
  sgcn-richness.pmtiles                   hex tiles: res 5 to 8 by zoom, source layer sgcn-richness
  sgcn-richness/stac-collection.json, sgcn-richness/README.md
"""
import json, os, subprocess
import boto3, duckdb

EP = os.environ.get("S3_ENDPOINT", "rook-ceph-rgw-nautiluss3.rook")
B, P = "public-swap", "california/swap-2025"
SRC = f"s3://{B}/{P}/sgcn-ranges/hex/h0=*/data_0.parquet"
HERE = os.path.dirname(os.path.abspath(__file__))

con = duckdb.connect()
for ext in ("httpfs", "spatial"):
    con.sql(f"LOAD {ext}")
con.sql("LOAD h3")
con.sql(f"""CREATE SECRET w (TYPE s3, KEY_ID '{os.environ["AWS_ACCESS_KEY_ID"]}',
            SECRET '{os.environ["AWS_SECRET_ACCESS_KEY"]}', ENDPOINT '{EP}', URL_STYLE 'path', USE_SSL false)""")

GROUPS = {"plants": "Plants", "invertebrates": "Invertebrates", "birds": "Birds", "mammals": "Mammals",
          "fish": "Fish", "amphibians": "Amphibians", "reptiles": "Reptiles"}
parts = ",\n".join(f"COUNT(DISTINCT SWAP_Scientific) FILTER (WHERE TaxGroup = '{g}')::SMALLINT AS {c}" for c, g in GROUPS.items())
con.sql(f"""CREATE TABLE r AS
  SELECT h8::UBIGINT AS h8,
         COUNT(DISTINCT SWAP_Scientific)::SMALLINT AS richness,
         COUNT(DISTINCT SWAP_Scientific) FILTER (WHERE regexp_matches(ListingStatus, 'Endangered|Threatened|Rare Plant'))::SMALLINT AS listed,
         {parts}
  FROM read_parquet('{SRC}', hive_partitioning = true)
  WHERE Range <> 'No Range'
  GROUP BY h8""")
con.sql("""CREATE TABLE rh AS SELECT r.*, h3_cell_to_parent(h8, 7)::UBIGINT AS h7, h3_cell_to_parent(h8, 6)::UBIGINT AS h6,
           h3_cell_to_parent(h8, 5)::UBIGINT AS h5, h3_cell_to_parent(h8, 0)::UBIGINT AS h0 FROM r""")
print(con.sql("SELECT COUNT(*) cells, MAX(richness) mx, round(AVG(richness), 2) mean FROM rh").fetchall(), flush=True)
con.sql(f"""COPY (SELECT * FROM rh ORDER BY h0, h8) TO 's3://{B}/{P}/sgcn-richness/hex'
            (FORMAT parquet, PARTITION_BY (h0), FILENAME_PATTERN 'data_{{i}}', OVERWRITE_OR_IGNORE)""")

# Hex tiles. Each zoom band draws one H3 resolution; a coarser cell carries the mean and the
# maximum of the res-8 cells under it, so the colour scale means the same at every zoom.
BANDS = [(5, 0, 6), (6, 7, 8), (7, 9, 9), (8, 10, 12)]
cols = ", ".join(["richness", "listed"] + list(GROUPS))
with open("/tmp/hex.geojsonl", "w") as f:
    for res, z0, z1 in BANDS:
        if res == 8:
            q = f"SELECT h8 AS cell, {cols}, richness AS richness_max FROM rh"
        else:
            avg = ", ".join(f"round(AVG({c}), 1) AS {c}" for c in cols.split(", "))
            q = f"SELECT h{res} AS cell, {avg}, MAX(richness) AS richness_max FROM rh GROUP BY 1"
        cur = con.execute(f"SELECT ST_AsGeoJSON(ST_GeomFromText(h3_cell_to_boundary_wkt(cell))) AS g, * EXCLUDE (cell) FROM ({q})")
        names = [d[0] for d in cur.description]
        n = 0
        while rows := cur.fetchmany(50000):
            for row in rows:
                props = {k: (float(v) if isinstance(v, float) else int(v)) for k, v in zip(names[1:], row[1:])}
                props["h3_res"] = res
                f.write(json.dumps({"type": "Feature", "geometry": json.loads(row[0]), "properties": props,
                                    "tippecanoe": {"minzoom": z0, "maxzoom": z1}}) + "\n")
                n += 1
        print(f"res {res}: {n} cells, zoom {z0}-{z1}", flush=True)

subprocess.run(["tippecanoe", "-o", "/tmp/sgcn-richness.pmtiles", "-l", "sgcn-richness", "-Z0", "-z12",
                "--no-tiny-polygon-reduction", "--no-feature-limit", "--no-tile-size-limit",
                "--no-line-simplification", "--force", "-P", "/tmp/hex.geojsonl"], check=True)

s3 = boto3.client("s3", endpoint_url=f"http://{EP}")
s3.upload_file("/tmp/sgcn-richness.pmtiles", B, f"{P}/sgcn-richness.pmtiles",
               ExtraArgs={"ContentType": "application/vnd.pmtiles"})
s3.upload_file(f"{HERE}/stac-collection.json", B, f"{P}/sgcn-richness/stac-collection.json",
               ExtraArgs={"ContentType": "application/json"})
s3.upload_file(f"{HERE}/README.md", B, f"{P}/sgcn-richness/README.md",
               ExtraArgs={"ContentType": "text/markdown"})
print(os.path.getsize("/tmp/sgcn-richness.pmtiles"), "bytes of pmtiles; published", flush=True)
