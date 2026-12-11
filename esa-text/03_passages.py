"""Cut every downloaded document into paragraph-sized passages and flag those that mention fire.

PDF text has no reliable paragraph marks (two-column layout, OCR in pre-1994 issues), so a passage is
a run of whole sentences of about 120-300 words. Federal Register PDFs are cut by page, so the first
page carries the end of the previous document and the last page the start of the next one; the rule
is trimmed to start at the last "DEPARTMENT OF THE INTERIOR" (or "Fish and Wildlife Service") on its
first page and to end at its "[FR Doc." line.

Outputs:
  passages.parquet   one row per passage of every document (also data/passages.parquet):
                     passage_id, doc_id, sci_names, common_names, doc_type, doc_date, title, url, page,
                     ordinal, text, fire_mention, n_fire_terms
  data/false_positives.csv  counts of excluded terms (firearm, fireworks, fire ant, ...)
  data/trim_log.csv         how each listing rule was trimmed
"""
import collections, pathlib, re, unicodedata
import pandas as pd

HERE = pathlib.Path(__file__).parent
man = pd.read_csv(HERE / "data" / "manifest.csv")
man = man[man.status == "ok"]
docs = pd.read_csv(HERE / "data" / "docs.csv")
sp = pd.read_csv(HERE / "data" / "species.csv")

FIRE = re.compile(r"\b(?:wild)?fires?\b|\bfire[- ]?(?:regime|return|suppression|frequency|interval|break|line)s?\b"
                  r"|\bburn(?:s|ed|ing|t)?\b|\bpost-?fire\b|\bprescribed (?:fire|burn)|\bfuels? (?:break|reduction|treatment)s?\b"
                  r"|\bfire-?(?:adapted|dependent|prone|fighting|fighters?|scarred|retardant)\b|\bfirefight\w*", re.I)
# terms that contain "fire"/"burn" but are not about fire; masked before matching and counted
FALSE = re.compile(r"\bfire ?arms?\b|\bfire ?works?\b|\bfire ants?\b|\bfired\b|\bgunfire\b|\bfire hydrants?\b"
                   r"|\bceasefire\b|\bForestry and Fire Protection\b|\bCAL ?FIRE\b|\bFire Safe Councils?\b|\bFire Island\b|(?<!Prescribed )(?<!prescribed )(?-i:\bBurns\b)(?= ?(?:et al|and|\(|\d|,))|\bfirefl(?:y|ies)\b", re.I)
SENT = re.compile(r"(?<=[.;:?!\"”)])\s+(?=[A-Z(\[\"“§])")


def clean(t):
    t = unicodedata.normalize("NFKC", t)          # ligatures: "ﬁre" -> "fire"
    t = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", t)   # rejoin words hyphenated at line ends
    return re.sub(r"[ \t\r\n]+", " ", t).strip()


def trim_rule(pages):
    """Return (pages, note): cut the previous document off page 0 and the next one after [FR Doc."""
    note = []
    first = pages[0]
    starts = [m.start() for m in re.finditer(r"DEPARTMENT\s+OF\s+THE\s+INTERIOR", first)]
    if not starts:
        starts = [m.start() for m in re.finditer(r"Fish\s+and\s+Wildlife\s+Service", first)]
    if starts:
        pages = [first[starts[-1]:]] + pages[1:]
        note.append("start trimmed")
    for i, p in enumerate(pages):
        m = re.search(r"\[\s*FR\s*Doc", p)
        if m and (i > 0 or len(p[:m.start()]) > 2000):
            pages = pages[:i] + [p[:m.start()]]
            note.append(f"end trimmed on page {i + 1}")
            break
    return pages, "; ".join(note) or "not trimmed"


def segment(pages):
    """Yield (page_index, text) passages of whole sentences, ~120-300 words."""
    sents = []
    for pi, p in enumerate(pages):
        for s in SENT.split(clean(p)):
            if s:
                sents.append((pi, s))
    buf, words, page = [], 0, None
    for pi, s in sents:
        if page is None:
            page = pi
        buf.append(s); words += len(s.split())
        if words >= 120 and (words >= 300 or s.endswith((".", ":", "?"))):
            yield page, " ".join(buf)
            buf, words, page = [], 0, None
    if buf:
        yield page, " ".join(buf)


names = docs.merge(sp, on="entity_id").groupby("doc_id").agg(
    sci_names=("sci_name", lambda s: "; ".join(sorted(set(s)))),
    common_names=("common_name", lambda s: "; ".join(sorted(set(s)))))
meta = docs.drop_duplicates("doc_id").set_index("doc_id")

rows, fp, trims = [], collections.Counter(), []
for d in man.itertuples():
    raw = (HERE / "data" / "text" / f"{d.doc_id}.txt").read_text()
    pages = raw.split("\f")
    m = meta.loc[d.doc_id]
    if m.doc_type == "listing_rule":
        pages, note = trim_rule(pages)
        trims.append({"doc_id": d.doc_id, "note": note, "n_chars_kept": sum(map(len, pages)), "n_chars_raw": len(raw)})
        page0, label = int(m.fr_page), "listing rule"
    else:
        page0, label = 1, "5-year review"
    for k, (pi, text) in enumerate(segment(pages)):
        for x in FALSE.finditer(text):
            fp[x.group(0).lower()] += 1
        n = len(FIRE.findall(FALSE.sub(" ", text)))
        rows.append({"passage_id": f"{d.doc_id}#{k}", "doc_id": d.doc_id,
                     "sci_names": names.sci_names.get(d.doc_id), "common_names": names.common_names.get(d.doc_id),
                     "doc_type": label, "doc_date": str(m.date), "title": m.title, "url": m.url,
                     "page": page0 + pi, "ordinal": k, "text": text, "fire_mention": n > 0, "n_fire_terms": n})

P = pd.DataFrame(rows)
P.to_parquet(HERE / "data" / "passages.parquet", index=False)
P.drop(columns=["fire_mention", "n_fire_terms"]).to_parquet(HERE / "passages.parquet", index=False)
pd.Series(fp, dtype=int).sort_values(ascending=False).rename("count").to_csv(HERE / "data" / "false_positives.csv", index_label="term")
pd.DataFrame(trims).to_csv(HERE / "data" / "trim_log.csv", index=False)
print(len(P), "passages in", P.doc_id.nunique(), "documents;", int(P.fire_mention.sum()), "mention fire, in",
      P[P.fire_mention].doc_id.nunique(), "documents")
print("excluded terms:", fp.most_common(15))
