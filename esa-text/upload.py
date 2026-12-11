"""Upload every file in the current directory to s3://public-usfws/esa-documents/california/.
Runs inside the publish pod (publish.sh); the credentials come from the pod's environment."""
import os, boto3
TYPES = {".parquet": "application/vnd.apache.parquet", ".csv": "text/csv", ".json": "application/json",
         ".md": "text/markdown", ".yaml": "application/yaml"}
s3 = boto3.client("s3", endpoint_url="http://rook-ceph-rgw-nautiluss3.rook")
for f in sorted(os.listdir(".")):
    ext = os.path.splitext(f)[1]
    if ext not in TYPES:
        continue
    s3.upload_file(f, "public-usfws", "esa-documents/california/" + f, ExtraArgs={"ContentType": TYPES[ext]})
    print("uploaded", f, flush=True)
