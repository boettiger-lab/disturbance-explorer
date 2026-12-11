"""Species-level results from the coded fire passages.

A passage is a threat finding when fire_threat >= THRESH and its direction is not "not a threat finding".
In a document covering several species, a passage counts for a species if it names that species
(scientific name, abbreviated binomial, epithet, or common name); a passage that names none of the
document's species counts for all of them.
A species is fire-threatened if at least one passage in its listing rule or latest 5-year review is a
threat finding for it.

Outputs: species_fire.csv, data/species_passage_links.parquet, printed summary tables.
"""
import os, pathlib, re
import pandas as pd

HERE = pathlib.Path(__file__).parent
LABEL = os.environ.get("DECISION_LABEL", "kev")
THRESH = float(os.environ.get("THRESH", 0.5))

sp = pd.read_csv(HERE / "data" / "species.csv")
docs = pd.read_csv(HERE / "data" / "docs.csv")
man = pd.read_csv(HERE / "data" / "manifest.csv")
P = pd.read_parquet(HERE / "data" / "passages.parquet")
C = pd.read_parquet(HERE / "data" / f"coded_{LABEL}.parquet")
F = P[P.fire_mention].merge(C, on="passage_id")

STOP = {"californica", "californicus", "californiense", "californiensis", "occidentalis", "pacifica", "species"}


def patterns(row):
    sci = re.sub(r"\(.*?\)|\bssp\.|\bvar\.|\bsubsp\.", " ", row.sci_name).split()
    pats = [re.escape(row.sci_name)]
    if len(sci) >= 2:
        pats.append(re.escape(f"{sci[0][0]}. {sci[1]}"))
        for ep in sci[1:]:
            if len(ep) >= 5 and ep.lower() not in STOP:
                pats.append(r"\b" + re.escape(ep) + r"\b")
    for cn in re.split(r"[()=]", row.common_name):
        cn = cn.strip()
        if len(cn) >= 6:
            pats.append(re.escape(cn))
    return re.compile("|".join(pats), re.I)


sp["pat"] = [patterns(r) for r in sp.itertuples()]
pat = sp.set_index("entity_id").pat

links = []
for doc_id, g in F.groupby("doc_id"):
    ents = docs[docs.doc_id == doc_id].entity_id.unique()
    for r in g.itertuples():
        named = [e for e in ents if pat[e].search(r.text)] if len(ents) > 1 else list(ents)
        for e in (named or ents):
            links.append({"entity_id": e, "passage_id": r.passage_id, "named": bool(named) or len(ents) == 1})
L = pd.DataFrame(links).merge(F, on="passage_id")
L["finding"] = (L.fire_threat >= THRESH) & (L.direction != "not a threat finding")
L.drop(columns=["text"]).to_parquet(HERE / "data" / "species_passage_links.parquet", index=False)

# documents per species
dd = docs.merge(man[["doc_id", "status"]], on="doc_id", how="left")
have_doc = dd[dd.status == "ok"].groupby("entity_id").doc_type.agg(lambda s: set(s))

out = []
for s in sp.itertuples():
    l = L[L.entity_id == s.entity_id]
    f = l[l.finding].sort_values("fire_threat", ascending=False)
    types = have_doc.get(s.entity_id, set())
    rec = {"entity_id": s.entity_id, "common_name": s.common_name, "sci_name": s.sci_name, "entity": s.entity,
           "taxon": s.taxon, "status": s.status, "listing_year": s.listing_year,
           "has_listing_rule_text": "listing_rule" in types, "has_5yr_review_text": "five_year_review" in types,
           "fire_mention": len(l) > 0,
           "fire_mention_listing_rule": (l.doc_type == "listing rule").any(),
           "fire_mention_5yr": (l.doc_type == "5-year review").any(),
           "fire_threatened": len(f) > 0,
           "threat_in_listing_rule": (f.doc_type == "listing rule").any(),
           "threat_in_5yr": (f.doc_type == "5-year review").any(),
           "directions": "; ".join(sorted(set(f.direction))),
           "n_finding_passages": len(f), "max_p_fire_threat": round(l.fire_threat.max(), 3) if len(l) else None}
    if len(f):
        b = f.iloc[0]
        rec.update(evidence=b.text, evidence_p=round(b.fire_threat, 3), evidence_direction=b.direction,
                   evidence_doc=f"{b.doc_type}, {b.doc_date}: {b.title}", evidence_url=b.url, evidence_page=b.page,
                   evidence_passage_id=b.passage_id)
    out.append(rec)
S = pd.DataFrame(out)
S.to_csv(HERE / "species_fire.csv", index=False)

n = len(S)
print(f"threshold {THRESH}, model {LABEL}")
print("species", n, "| any document text", (S.has_listing_rule_text | S.has_5yr_review_text).sum(),
      "| listing rule text", S.has_listing_rule_text.sum(), "| 5yr text", S.has_5yr_review_text.sum())
print("fire mention", S.fire_mention.sum(), "| fire-threatened", S.fire_threatened.sum())
print("threat source: listing rule only", (S.threat_in_listing_rule & ~S.threat_in_5yr).sum(),
      "| 5yr only", (~S.threat_in_listing_rule & S.threat_in_5yr).sum(),
      "| both", (S.threat_in_listing_rule & S.threat_in_5yr).sum())
print(S.groupby("taxon").agg(n=("entity_id", "size"), mention=("fire_mention", "sum"), threatened=("fire_threatened", "sum")).sort_values("n", ascending=False))
S["decade"] = (S.listing_year // 10 * 10).astype(str) + "s"
print(S.groupby("decade").agg(n=("entity_id", "size"), mention=("fire_mention", "sum"), threatened=("fire_threatened", "sum"),
                              mention_lr=("fire_mention_listing_rule", "sum"), threat_lr=("threat_in_listing_rule", "sum")))
dirs = S[S.fire_threatened].directions.str.split("; ").explode().value_counts()
print("species by direction (a species can have several):"); print(dirs)
for t in (0.3, 0.5, 0.7, 0.9):
    fl = L[(L.fire_threat >= t) & (L.direction != "not a threat finding")]
    print(f"sensitivity: threshold {t}: {fl.entity_id.nunique()} species")
print("named-only attribution:", L[L.finding & L.named].entity_id.nunique(), "species")
