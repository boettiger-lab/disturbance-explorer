"""Download each document in data/docs.csv and extract its text with PyMuPDF.

Federal Register listing rules come from govinfo's link service (govinfo.gov/link/fr/VOL/PAGE).
From 1994 on it redirects to the rule's own PDF; before that it redirects to the whole daily issue
(FR-YYYY-MM-DD.pdf#page=N). That offset is often wrong, so we locate the rule's first page from the
printed page numbers and cut out its pages. Issue PDFs are kept in $DL for reruns.
5-year reviews are PDFs on ECOS's document store.

Outputs: data/text/<doc_id>.txt, data/manifest.csv
Usage: python3 -I 02_fetch.py   (bulk PDFs go to $DL, default /tmp/esa-text-dl)
"""
import collections, concurrent.futures as cf, json, os, pathlib, re, time
import pandas as pd, pymupdf, requests

HERE = pathlib.Path(__file__).parent
TXT = HERE / "data" / "text"; TXT.mkdir(parents=True, exist_ok=True)
DL = pathlib.Path(os.environ.get("DL", "/tmp/esa-text-dl")); DL.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research script)"}

docs = pd.read_csv(HERE / "data" / "docs.csv")
uniq = docs.drop_duplicates("doc_id")
MAN = HERE / "data" / "manifest.csv"
prev = pd.read_csv(MAN).set_index("doc_id") if MAN.exists() else pd.DataFrame()


def get(url, dest):
    side = dest.with_suffix(".redirect.json")
    if dest.exists() and side.exists():          # reuse a completed download
        final, loc = json.loads(side.read_text())
        return final, loc
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=300, allow_redirects=True, stream=True)
            loc = [h.headers.get("Location", "") for h in r.history]
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            side.write_text(json.dumps([r.url, loc]))
            return r.url, loc
        except Exception as e:
            err = e
            time.sleep(5 * (attempt + 1))
    raise err


def header_number(page, p0):
    """The printed FR page number in the page header (number nearest p0 within 1500), or None."""
    text = page.get_text()
    head = text[:250] + " " + text[-120:]
    cands = [int(m.group(1).replace(" ", "")) for m in re.finditer(r"(?<![\d.,/-])(\d[\d ]{1,6}\d)(?![\d,])", head)]
    cands = [v for v in cands if abs(v - p0) <= 1500]
    return min(cands, key=lambda v: abs(v - p0)) if cands else None


def find_page(doc, p0):
    """Page index of printed FR page p0. First look for a page headed p0 whose neighbour is headed p0 +/- 1
    (issues split into Parts break any single offset). Otherwise printed numbers run base + i through the
    issue, so take the most common offset (number - index); contents pages listing other numbers are outvoted."""
    heads = [header_number(doc[i], p0) for i in range(doc.page_count)]
    for i, v in enumerate(heads):
        if v == p0 and ((i + 1 < len(heads) and heads[i + 1] == p0 + 1) or (i > 0 and heads[i - 1] == p0 - 1)):
            return i, "printed page number p0 with consecutive neighbour"
    for d in (0, 1, -1, 2, -2):
        for i, v in enumerate(heads):
            if v == p0 + d and 0 <= i - d < len(heads):
                return i - d, f"printed page number p0{d:+d}" if d else "printed page number p0"
    offs = collections.Counter(v - i for i, v in enumerate(heads) if v is not None)
    if not offs:
        return None, None
    base, votes = offs.most_common(1)[0]
    start = p0 - base
    if votes < 3 or not 0 <= start < doc.page_count:
        return None, None
    return start, f"printed page numbers (offset {base}, {votes} pages agree)"


def fetch(row):
    out = TXT / f"{row.doc_id}.txt"
    rec = {"doc_id": row.doc_id, "doc_type": row.doc_type, "date": row.date, "url": row.url}
    if row.doc_id in prev.index and prev.loc[row.doc_id, "status"] in ("ok", "no_text_layer") \
            and not ("issue pages" in str(prev.loc[row.doc_id, "note"]) and "; verified" not in str(prev.loc[row.doc_id, "note"])):
        return {**prev.loc[row.doc_id].to_dict(), "doc_id": row.doc_id}
    pdf = DL / f"{row.doc_id}.pdf"
    try:
        final, locs = get(row.url, pdf)
        doc = pymupdf.open(pdf)
        frag = next((l for l in locs[::-1] if "#page=" in l), "")
        whole_issue = re.search(r"/FR-\d{4}-\d{2}-\d{2}\.pdf", final) is not None
        note = ""
        if row.doc_type == "listing_rule" and whole_issue:
            # govinfo's #page= offset is often wrong for old issues (page=1, or hundreds of pages off),
            # so locate the rule by the printed Federal Register page number in each page's header
            p0, n = int(row.fr_page), int(row.fr_page_end - row.fr_page + 1)
            if n < 1 or n > 150:   # ECOS page range is malformed (e.g. "43 FR 17910 179"); take 15 pages, 03 trims at [FR Doc.
                n, note = 15, "page range malformed in ECOS, took 15 pages; "
            start, how = find_page(doc, p0)
            if start is None:
                start, how = int(frag.split("#page=")[1]) - 1 if frag else 0, "govinfo #page offset (unverified)"
            pages = range(start, min(start + n, doc.page_count))
            h = header_number(doc[start], p0)
            how += "; verified" if h == p0 else f"; first page header reads {h}"
            note += f"issue pages {start + 1}-{pages[-1] + 1} of {doc.page_count}; start located by {how}"
        else:
            pages = range(doc.page_count)
        text = "\f".join(doc[i].get_text() for i in pages)  # form feed between pages
        npages = len(pages)
        doc.close()
        chars_per_page = len(text.strip()) / max(npages, 1)
        rec.update(final_url=final, n_pages=npages, n_chars=len(text), chars_per_page=round(chars_per_page),
                   note=note)
        if chars_per_page < 200:
            rec["status"] = "no_text_layer"
        else:
            rec["status"] = "ok"
            out.write_text(text)
    except Exception as e:
        rec.update(status="failed", note=repr(e)[:200])
    return rec


with cf.ThreadPoolExecutor(int(os.environ.get("FETCH_THREADS", 6))) as ex:
    recs = list(ex.map(fetch, uniq.itertuples()))
man = pd.DataFrame(recs)
man.to_csv(MAN, index=False)
print(man.groupby(["doc_type", "status"]).size())
print(man[man.note.fillna("").str.contains("not found|failed|Error", regex=True)][["doc_id", "status", "note"]].to_string())
