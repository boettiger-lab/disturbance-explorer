"""Fit one species of the open MoBI replication (California), for an Indexed Job.

Reads SPECIES (a JSON list of [scientific name, taxonomic group]) and
JOB_COMPLETION_INDEX, fits hexsdm over California at H3 resolution 8 with a
10th-percentile training-presence threshold (MoBI's most common rule), and
writes a status file next to the run under s3://public-output/sdm/open-mobi-ca/.
A fit that fails for lack of data still exits 0, so it is recorded, not retried.
"""
import json, os, time

from hexsdm import outputs, pipeline

SPEC = {"domain": {"type": "region", "region": "US-CA"}, "resolution": 8,
        "threshold": "p10", "background": {"bias": "target_group"}}

species = json.loads(os.environ["SPECIES"])
i = int(os.environ["JOB_COMPLETION_INDEX"])
name, group = species[i]
spec = {"occurrences": {"gbif": {"species": name}}, **SPEC}
rid = pipeline.run_id(pipeline.normalize(spec))
status = {"index": i, "species": name, "group": group, "run_id": rid, "spec": spec}
t0 = time.time()
try:
    s = pipeline.run(spec, log=lambda m: print(m, flush=True))
    status |= {"status": "done", "occurrences": s.get("occurrences"), "cv_metrics": s.get("cv_metrics"),
               "threshold": s.get("threshold"), "suitable_area_km2": s.get("suitable_area_km2"),
               "background_bias": s.get("background_bias"), "final_model": s.get("final_model")}
except Exception as e:  # recorded; most are too few records
    status |= {"status": "failed", "error": str(e)[:2000]}
status["seconds"] = round(time.time() - t0, 1)
outputs.store(f"open-mobi-ca/status/{i:03d}.json", json.dumps(status, default=str), "application/json")
print(json.dumps({k: status[k] for k in ("index", "species", "status", "run_id", "seconds")}), flush=True)
