"""Code the fire passages with a Jev-protocol decision model, using codebooks/esa-fire.yaml.

Configuration (environment):
  DECISION_URL     endpoint, default https://openrouter.ai/api/v1/systemone (Jev on OpenRouter);
                   https://kev.carlboettiger.info/v1/systemone is Kev, a free fallback on cirrus
  DECISION_MODEL   optional "model" field for the request body, default ~typesafe/jev-latest when
                   DECISION_URL is unset; leave empty for Kev
  DECISION_TOKEN   bearer token (required)
  DECISION_LABEL   cache/output label, default "jev"
  DECISION_CONCURRENCY  requests in flight, default 8
The token is never printed or written.

The state is a header (document title and California listed species covered) plus the passage.
Answers are cached in data/cache_<label>.jsonl keyed by hash(codebook, state), so reruns are cheap.

Outputs: coded.parquet (passage_id; fire_threat probability; direction label and its probability;
         NULL for passages not sent to the model) and data/coded_<label>.parquet (same, fire passages only,
         with all direction probabilities).
"""
import concurrent.futures as cf, hashlib, json, os, pathlib, threading, time
import pandas as pd, requests, yaml

HERE = pathlib.Path(__file__).parent
URL = os.environ.get("DECISION_URL", "https://openrouter.ai/api/v1/systemone")
MODEL = os.environ.get("DECISION_MODEL", "~typesafe/jev-latest" if "DECISION_URL" not in os.environ else "") or None
LABEL = os.environ.get("DECISION_LABEL", "jev")
CONC = int(os.environ.get("DECISION_CONCURRENCY", 8))


def token():
    t = os.environ.get("DECISION_TOKEN")
    if not t:
        raise SystemExit("set DECISION_TOKEN")
    return t


AUTH = {"Authorization": f"Bearer {token()}"}
CODEBOOK = yaml.safe_load(open(HERE / "codebooks" / "esa-fire.yaml"))
QUESTIONS = CODEBOOK["passes"]["fire"]
QHASH = hashlib.sha1(json.dumps([QUESTIONS, MODEL], sort_keys=True).encode()).hexdigest()[:10]

CACHE = HERE / "data" / f"cache_{LABEL}.jsonl"
cache = {}
if CACHE.exists():
    for line in open(CACHE):
        r = json.loads(line); cache[r["key"]] = r["answers"]
lock = threading.Lock()


def ask(state):
    k = hashlib.sha1((QHASH + state).encode()).hexdigest()
    if k in cache:
        return cache[k]
    body = {"state": state, "questions": QUESTIONS}
    if MODEL:
        body["model"] = MODEL
    for attempt in range(6):
        try:
            r = requests.post(URL, headers=AUTH, json=body, timeout=300)
            r.raise_for_status()
            ans = r.json()["answers"]
            break
        except (requests.RequestException, KeyError, ValueError) as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if attempt == 5 or status in (400, 401, 403, 404):
                raise RuntimeError(f"decision request failed (HTTP {status})") from None
            time.sleep(3 * (attempt + 1))
    with lock:
        cache[k] = ans
        with open(CACHE, "a") as f:
            f.write(json.dumps({"key": k, "answers": ans}) + "\n")
    return ans


def main():
    P = pd.read_parquet(HERE / "data" / "passages.parquet")
    F = P[P.fire_mention].copy()
    F["state"] = [f"Document: {t}\nListed species covered (California): {c} ({s})\n\nPassage: {x}"
                  for t, c, s, x in zip(F.title, F.common_names, F.sci_names, F.text)]
    t0 = time.time()
    with cf.ThreadPoolExecutor(CONC) as ex:
        answers = list(ex.map(ask, F.state))
    print(f"{len(F)} passages coded in {time.time() - t0:.0f} s with {LABEL}")
    out = pd.DataFrame({"passage_id": F.passage_id.values,
                        "fire_threat": [a["fire_threat"]["noul"] for a in answers],
                        "direction": [a["direction"]["choice"] for a in answers],
                        "direction_p": [a["direction"]["probabilities"][a["direction"]["choice"]] for a in answers],
                        "direction_probs": [json.dumps(a["direction"]["probabilities"]) for a in answers]})
    out.to_parquet(HERE / "data" / f"coded_{LABEL}.parquet", index=False)
    coded = P[["passage_id"]].merge(out.drop(columns="direction_probs"), how="left")
    coded.to_parquet(HERE / "coded.parquet", index=False)
    print(out.direction.value_counts().to_dict())
    print(out.fire_threat.describe().round(3).to_dict())


if __name__ == "__main__":
    main()
