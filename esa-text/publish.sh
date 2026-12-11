#!/usr/bin/env bash
# Upload the built tables to s3://public-usfws/esa-documents/california/ through a short-lived pod
# in the biodiversity namespace, which holds the S3 credentials (Secret `aws`). The files and
# upload.py go in over stdin as a tar, so the pod never waits; it is removed when the upload ends.
# Usage: ./publish.sh BUILD_DIR   (the directory run_all.sh wrote to)
set -euo pipefail
B=${1:?build dir}
HERE=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
cp "$B/passages.parquet" "$B/coded.parquet" "$B/species_fire.csv" "$B/data/manifest.csv" "$B/data/validation.csv" "$stage/"
cp "$B/data/coded_kev_final.parquet" "$stage/coded_kev.parquet"
cp "$B/data/species_fire_kev.csv" "$stage/"
cp "$HERE/codebooks/esa-fire.yaml" "$HERE/README.md" "$HERE/stac-collection.json" "$HERE/upload.py" "$stage/"
overrides=$(cat <<JSON
{"spec": {"automountServiceAccountToken": false,
  "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {"nodeSelectorTerms": [
    {"matchExpressions": [{"key": "topology.kubernetes.io/region", "operator": "In", "values": ["us-west"]}]}]}}},
  "containers": [{"name": "esa-text-publish", "image": "ghcr.io/boettiger-lab/datasets:latest",
    "stdin": true, "stdinOnce": true,
    "command": ["bash", "-c", "set -e; mkdir -p /tmp/u; tar x -C /tmp/u; cd /tmp/u; python3 upload.py"],
    "env": [
      {"name": "AWS_ACCESS_KEY_ID", "valueFrom": {"secretKeyRef": {"name": "aws", "key": "AWS_ACCESS_KEY_ID"}}},
      {"name": "AWS_SECRET_ACCESS_KEY", "valueFrom": {"secretKeyRef": {"name": "aws", "key": "AWS_SECRET_ACCESS_KEY"}}}],
    "resources": {"requests": {"cpu": "500m", "memory": "1Gi"}, "limits": {"cpu": "500m", "memory": "1Gi"}}}]}}
JSON
)
tar c -C "$stage" . | kubectl -n biodiversity run esa-text-publish --rm -i --restart=Never --quiet \
  --image=ghcr.io/boettiger-lab/datasets:latest --overrides="$overrides"
rm -rf "$stage"
