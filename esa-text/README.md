# Fire as a threat to ESA-listed species in California

This directory measures how many ESA-listed species in California the US Fish and Wildlife Service
finds threatened by fire, and in which direction, from the Service's own listing rules and 5-year
reviews. It replaces a global IUCN statistic (Kelly et al. 2020) with California numbers.

The tables are published at `s3://public-usfws/esa-documents/california/` and served to the app's
chat by its text server (`k8s/text-query.yaml`). The documents are US government works in the
public domain.

## Method

1. **Species.** All Endangered or Threatened entities whose current range includes California, from
   the ECOS pullreports API (`/species/report/species/export`, filters
   `/species/range_state@abbrev = 'CA'` and `/species@status_category = 'Listed'`; column ids from
   `species.json` metadata, saved as `data/ecos_report_metadata.json`). That gives 293 entities. We keep
   291 and drop 2 non-essential experimental populations. NMFS-only species (salmon and steelhead
   ESUs, whales) are not in this FWS list. Pulled 2026-12-11.
2. **Documents** (`01_species_docs.py`, `02_fetch.py`).
   - The listing rule is the ECOS final listing rule published on or up to 45 days before the
     entity's listing date, or else the earliest final rule. Two rules were added by hand because
     ECOS links none (Santa Barbara California tiger salamander and the Southern Sierra Nevada fisher).
     All rules come from govinfo (`govinfo.gov/link/fr/VOL/PAGE`). Before about 1994 that link returns
     the whole daily issue, and its `#page=` offset is often wrong (Parts are paginated separately).
     We therefore find the rule by its printed page numbers and cut out its pages. `03` then trims the
     neighbouring documents at "DEPARTMENT OF THE INTERIOR" and "[FR Doc.".
   - The 5-year review is the most recent ECOS "Five Year Review" document.
   - Text is extracted with PyMuPDF. The manifest is `data/manifest.csv`.
3. **Passages** (`03_passages.py`). Each document is split into runs of whole sentences of about
   120–300 words (PDF text has no reliable paragraph marks). A passage mentions fire if it matches
   fire, wildfire, burn, fire regime, fire suppression, prescribed fire, fuel break and similar terms.
   Terms that are not about fire are masked first and counted in `data/false_positives.csv`: CAL FIRE
   and "Department of Forestry and Fire Protection" (71), firearm(s) (6), fireworks (5), the surname
   Burns (6) and Fire Safe Councils (1).
4. **Decision model** (`04_code.py`, `codebooks/esa-fire.yaml`). Each fire passage is sent to the
   model with a header giving the document title and the California species it covers. The model
   answers `fire_threat` (noul) and `direction` (choice: more fire / fire suppression / post-fire
   effects / fire management / not a threat finding). Answers are cached in `data/cache_<label>.jsonl`.
   The endpoint is configurable through `DECISION_URL`, `DECISION_MODEL`, `DECISION_TOKEN`,
   `DECISION_LABEL` and `DECISION_CONCURRENCY`. The default is Kev on cirrus, with the token read from
   `LAYA_API_KEY` in `module-3-key/.laya.env`.
5. **Species results** (`05_results.py`). A passage is a **threat finding** when `fire_threat >= 0.5`
   and `direction` is not "not a threat finding". In a document covering several species, a passage
   counts for every species it names. If it names none of them, it counts for all of them. A species
   is **fire-threatened** if at least one such passage appears in its listing rule or latest 5-year
   review. A **mention** is any passage matching the fire pattern, reference-list entries included.
6. **Validation** (`06_validate.py`). The sample is 24 passages, 3 per Kev probability bin
   (<0.2, 0.2–0.5, 0.5–0.8, ≥0.8) for each document type. I labelled them blind; the labels are in
   `data/validation.csv`.

Run everything with `./run_all.sh` (`REFRESH_ECOS=1` re-pulls ECOS; `DL` sets the PDF cache, default `/tmp/esa-text-dl`: about 9 GB, so keep it on fast local disk, never the home directory).

## Results (Jev, 2026-12-11)

Coded with Jev (`~typesafe/jev-latest` on OpenRouter): 2,310 fire passages in 33 s. A first run with
Kev is kept for comparison in `coded_kev.parquet` and `species_fire_kev.csv`.

| | species |
|---|---|
| CA-listed (E/T) | 291 |
| with any document text | 291 (listing rule 291, 5-year review 276) |
| any fire mention | 249 |
| fire-threatened (threshold 0.5) | **176** (thresholds 0.3 / 0.7 / 0.9: 185 / 149 / 93) |
| threat found in listing rule only / 5-year review only / both | 54 / 51 / 71 |
| fire-threatened counting only passages that name the species | 169 |

Among the 176 fire-threatened species (a species can have several directions): more fire 120, fire
suppression 89, fire management 57, post-fire effects 35.

| taxon | n | mention | threatened |
|---|---|---|---|
| flowering plants | 172 | 155 | 112 |
| insects | 25 | 22 | 17 |
| mammals | 24 | 20 | 12 |
| fishes | 19 | 11 | 4 |
| birds | 16 | 10 | 8 |
| amphibians | 15 | 14 | 11 |
| reptiles | 8 | 6 | 4 |
| crustaceans | 8 | 7 | 4 |
| conifers | 3 | 3 | 3 |
| snails | 1 | 1 | 1 |

By listing decade (n / threatened / threatened in the listing rule itself): 1960s 11/3/0; 1970s
30/11/0; 1980s 32/10/4; 1990s 169/113/84; 2000s 26/20/19; 2010s 9/8/7; 2020s 14/11/11. No listing rule
before 1980 mentions fire, so fire findings for those species come from 5-year reviews.

Per-species table: `species_fire.csv`, with the best evidence passage quoted verbatim plus its
document, URL and page.

## Validation

24 passages were labelled blind, sampled by Kev probability bin and document type (3 per bin for each
document type). After CAL FIRE agency names were masked, 22 remain fire passages.

- **Jev:** agrees on 18 of 22. No false positives: none of the 7 passages labelled not a threat was
  flagged. It missed 4 of 15 labelled threats, all scored 0.26 to 0.35 (plants bulldozed during fire
  suppression, a population reduced by wildfire, a weak "emerging threat" sentence, iceplant invading
  after prescribed fire). The direction matched on 14 of 15 labelled threats.
- **Kev:** agrees on 17 of 22, also with no false positives, and matched the direction on 11 of 15.

Both models err toward missing threats, so 176 is probably a lower bound. The sample was stratified on
Kev's probabilities, so it is a weaker test of Jev, and these are not population error rates.

## Known gaps and failure modes

- Two 5-year reviews are scans with no text layer and were not OCR'd (ECOS `species_nonpublish/1027.pdf`
  and `2530.pdf`). Thirteen species have no 5-year review on ECOS.
- No listing rule from 1967 to 1979 has a fire passage. They are short lists or brief determinations.
- Pre-1994 OCR is noisy. On 10 of the 64 rules cut from whole issues, the first page's printed number
  did not OCR as expected. I checked those first pages by hand, and each contains the start of the rule.
- Attribution in multi-species rules rests on name matching. A passage that names no species counts
  for all of them.
- The model scores a passage, not a document. A rule that discusses fire and then dismisses it can still
  contribute a high-scoring passage.

## Rerunning the coding

`04_code.py` defaults to Jev and needs `DECISION_TOKEN`. Kev on cirrus is a free fallback:

    DECISION_URL=https://kev.carlboettiger.info/v1/systemone DECISION_MODEL= DECISION_LABEL=kev \
    DECISION_TOKEN=... sh -c 'python3 -I 04_code.py && python3 -I 05_results.py'

Answers are cached by model, so a rerun costs nothing for passages already coded.

## Files

Published at `s3://public-usfws/esa-documents/california/`:

- `passages.parquet`: every passage of every document (28,730).
- `coded.parquet`: Jev's codes, NULL for passages not sent to the model.
- `coded_kev.parquet`: Kev's codes for the same fire passages.
- `species_fire.csv` and `species_fire_kev.csv`: the per-species tables.
- `manifest.csv`: every document, with its URL and extraction status.
- `validation.csv`: the hand labels.
- `esa-fire.yaml`: the codebook.

In this directory: the scripts `01`–`06`, `run_all.sh`, `publish.sh` with `upload.py`, the STAC record and the codebook. Running the
pipeline writes ECOS exports, extracted text and logs to `data/` and the PDF cache (about 9 GB) to `$DL`, by default `/tmp/esa-text-dl`.
