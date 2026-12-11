"""Hand validation of the decision-model codes.

  python3 -I 06_validate.py sample   draw 24 fire passages: 3 per fire_threat bin (<0.2, 0.2-0.5, 0.5-0.8, >=0.8)
                                     x doc type (listing rule, 5-year review); writes data/validation.csv
  python3 -I 06_validate.py score    compare hand labels in data/validation.csv (columns hand_threat 0/1,
                                     hand_direction) with the model codes (threat finding = fire_threat >= THRESH
                                     and direction != "not a threat finding")
"""
import os, pathlib, sys
import pandas as pd

HERE = pathlib.Path(__file__).parent
LABEL = os.environ.get("DECISION_LABEL", "kev")
THRESH = float(os.environ.get("THRESH", 0.5))
V = HERE / "data" / "validation.csv"

if sys.argv[1] == "sample":
    P = pd.read_parquet(HERE / "data" / "passages.parquet")
    C = pd.read_parquet(HERE / "data" / f"coded_{LABEL}.parquet")
    F = P.merge(C, on="passage_id")
    F["bin"] = pd.cut(F.fire_threat, [0, 0.2, 0.5, 0.8, 1.0], include_lowest=True, right=False)
    S = F.groupby(["bin", "doc_type"], observed=True, group_keys=False).apply(lambda g: g.sample(min(3, len(g)), random_state=7), include_groups=False)
    S = S[["passage_id", "doc_type", "doc_date", "sci_names", "title", "text", "fire_threat", "direction", "direction_p"]]
    S["hand_threat"], S["hand_direction"], S["hand_note"] = "", "", ""
    S.to_csv(V, index=False)
    print(len(S), "passages written to", V)
else:
    S = pd.read_csv(V)
    C = pd.read_parquet(HERE / "data" / f"coded_{LABEL}.parquet")
    S = S.drop(columns=["fire_threat", "direction", "direction_p"]).merge(C, on="passage_id")
    S["model_threat"] = ((S.fire_threat >= THRESH) & (S.direction != "not a threat finding")).astype(int)
    S["hand_threat"] = S.hand_threat.astype(int)
    print(f"{LABEL}: threat agreement {(S.model_threat == S.hand_threat).sum()}/{len(S)}")
    print(pd.crosstab(S.hand_threat, S.model_threat, rownames=["hand"], colnames=[LABEL]))
    S["dir_ok"] = [d in h.split("|") for d, h in zip(S.direction, S.hand_direction)]  # "|" separates acceptable labels
    t = S[S.hand_threat == 1]
    print(f"direction agreement on hand-labelled threats: {t.dir_ok.sum()}/{len(t)}")
    print(f"direction agreement, all: {S.dir_ok.sum()}/{len(S)}")
    print(S.groupby(pd.cut(S.fire_threat, [0, .2, .5, .8, 1]), observed=True).hand_threat.agg(["size", "mean"]))
    print(S[S.model_threat != S.hand_threat][["passage_id", "fire_threat", "direction", "hand_direction", "hand_note"]].to_string())
