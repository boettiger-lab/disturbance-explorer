"""Build the CA-listed species table and the document list (listing rule + latest 5-year review).

Inputs (ECOS pullreports exports, saved in data/):
  ecos_species_ca_listed.json  /species@... filter range_state@abbrev='CA', status_category='Listed'
  ecos_fedreg_pubs.json        /species/fedreg_publication for the same species
  ecos_documents.json          /species/document for the same species
Outputs: data/species.csv, data/docs.csv
"""
import json, pathlib, re
import pandas as pd

D = pathlib.Path(__file__).parent / "data"

sp = json.load(open(D / "ecos_species_ca_listed.json"))
cols = [c["id"] for c in sp["meta"]["columns"]]
rows = []
for r in sp["data"]:
    rec = dict(zip(cols, r))
    rec["profile_url"] = rec["sn"]["url"]
    rec["sn"] = rec["sn"]["value"]
    rows.append(rec)
species = pd.DataFrame(rows).rename(columns={"id": "entity_id", "cn": "common_name", "sn": "sci_name",
                                             "group": "taxon", "desc": "entity"})
species = species[species.status.isin(["Endangered", "Threatened"])].copy()
species["listing_date"] = pd.to_datetime(species.listing_date, format="%m-%d-%Y")
species["listing_year"] = species.listing_date.dt.year
species = species.drop(columns=["abbrev", "more_info_url"])

# Federal Register final listing rules
fr = json.load(open(D / "ecos_fedreg_pubs.json"))["data"]
fr = pd.DataFrame([{"entity_id": r[0], "pub_id": r[2], "title": r[3]["value"], "url": r[3]["url"],
                    "pub_page": r[4], "date": pd.to_datetime(r[5], format="%m-%d-%Y"), "pub_type": r[6],
                    "action_type": r[7], "action_option": r[8]} for r in fr])
final = fr[(fr.pub_type == "Final") & (fr.action_type == "Listing")
           & fr.action_option.isin(["Endangered", "Threatened"])].copy()

docs = []
for s in species.itertuples():
    f = final[final.entity_id == s.entity_id]
    # the rule published on (or within 45 days before) the entity's listing date; else the earliest final rule
    near = f[(f.date <= s.listing_date) & (f.date >= s.listing_date - pd.Timedelta(45, unit='D'))]
    pick = near if len(near) else f.sort_values("date").head(1)
    for r in pick.itertuples():
        m = re.match(r"(\d+) FR (\d+)(?: (\d+))?", r.pub_page or "")
        vol, p0, p1 = (int(m.group(1)), int(m.group(2)), int(m.group(3) or m.group(2))) if m else (None, None, None)
        docs.append({"entity_id": s.entity_id, "doc_type": "listing_rule", "date": r.date.date(), "title": r.title,
                     "url": r.url.split("?")[0] + "?link-type=pdf", "fr_vol": vol, "fr_page": p0, "fr_page_end": p1,
                     "matched_listing_date": bool(len(near))})

# ECOS links no final listing rule to these two entities; added by hand from the Federal Register
MANUAL = {8395: ("Final Rule To List the Santa Barbara County Distinct Population of the California Tiger Salamander as Endangered",
                 "2000-09-21", 65, 57242, 57264),
          11653: ("Endangered and Threatened Wildlife and Plants; Endangered Species Status for Southern Sierra Nevada Distinct Population Segment of Fisher",
                  "2020-05-15", 85, 29532, 29589)}
have = {d["entity_id"] for d in docs}
for eid, (title, date, vol, p0, p1) in MANUAL.items():
    if eid in set(species.entity_id) and eid not in have:
        docs.append({"entity_id": eid, "doc_type": "listing_rule", "date": pd.Timestamp(date).date(), "title": title,
                     "url": f"https://www.govinfo.gov/link/fr/{vol}/{p0}?link-type=pdf", "fr_vol": vol, "fr_page": p0,
                     "fr_page_end": p1, "matched_listing_date": False})

# most recent final 5-year review
dd = json.load(open(D / "ecos_documents.json"))["data"]
dd = pd.DataFrame([{"entity_id": r[0], "doc_type": r[2], "qual": r[3], "title": r[4]["value"], "url": r[4]["url"],
                    "date": pd.to_datetime(r[5], format="%m-%d-%Y")} for r in dd if r[4]])
fy = dd[(dd.doc_type == "Five Year Review")].sort_values("date").groupby("entity_id").tail(1)
for r in fy.itertuples():
    if r.entity_id in set(species.entity_id):
        docs.append({"entity_id": r.entity_id, "doc_type": "five_year_review", "date": r.date.date(), "title": r.title,
                     "url": r.url})

docs = pd.DataFrame(docs)
docs["doc_id"] = docs.url.map(lambda u: re.sub(r"[^A-Za-z0-9]+", "_", u.split("//")[1].split("?")[0])[-80:])
species.to_csv(D / "species.csv", index=False)
docs.to_csv(D / "docs.csv", index=False)
print(len(species), "species;", species.taxon.value_counts().to_dict())
print(docs.groupby("doc_type").agg(entities=("entity_id", "nunique"), docs=("url", "nunique")))
print("listing rules not matched to listing date:", (~docs.matched_listing_date.fillna(True).astype(bool)).sum())
print("no listing rule:", sorted(set(species.entity_id) - set(docs[docs.doc_type == "listing_rule"].entity_id)))
print("no 5yr:", len(set(species.entity_id) - set(docs[docs.doc_type == "five_year_review"].entity_id)))
