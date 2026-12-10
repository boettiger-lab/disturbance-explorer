# Open replication of MoBI imperiled-species richness, California

An open, approximate replication of NatureServe's Map of Biodiversity Importance (MoBI)
species richness for California, made by the Boettiger Lab (UC Berkeley) for the
Disturbance Explorer demonstration app. This is not a NatureServe product.

MoBI (Hamilton et al. 2022, Ecological Applications 32:e2534, doi:10.1002/eap.2534) stacks
expert-reviewed habitat models for 2,216 imperiled species of the contiguous US, fit to
Natural Heritage Network occurrence records that are not public. This replication fits the
same kind of model to public data only, for the 304 MoBI species that are also California
Species of Greatest Conservation Need (2025 State Wildlife Action Plan).

## Method

- **Species.** The MoBI species list (Smyth 2021, doi:10.6084/m9.figshare.14687625) matched
  by scientific name to the California SGCN list: 304 species.
- **Occurrences.** GBIF 2026-09 snapshot, quality-filtered, coordinate uncertainty 1 km or
  less, isolated outliers removed (hexsdm defaults).
- **Model.** hexsdm (github.com/SchmidtDSE/hexsdm, image 7ba333c) random forest and GLM
  ensemble, weighted by spatial-block cross-validated AUC, over California at H3 resolution 8,
  with CHELSA climate, terrain, land cover and human modification as predictors and a
  target-group background (GBIF records of the same class).
- **Range.** The suitability surface cut at the 10th-percentile training-presence threshold,
  the rule MoBI used most often.
- **Richness.** The number of species whose range covers each resolution-8 cell.

## Files

| Path | What it holds |
|---|---|
| `species.parquet` | One row per species: group, status (done or failed, and why), run id, GBIF records kept and dropped, CV AUC and Boyce index, threshold, suitable area |
| `richness/hex/h0=*/data_0.parquet` | Per resolution-8 cell: `richness` (all fitted species), `richness_30` (fits with 30 or more occupied cells), parents h7, h6, h5, h0 |
| `runs/<run_id>/` | Each fit: `predictions.parquet` (suitability and range per cell), `range.geojson`, `summary.json` |
| `status/<index>.json` | The batch job's record of each species |

## Results (December 2026)

- 230 of 304 species fitted; 74 failed, 60 of them plants, mostly for too few GBIF locations
  after the 1 km uncertainty filter. Sensitive species' public coordinates are often blurred
  (Nelson's antelope squirrel lost 81% of its records to the filter). A few names differ in
  GBIF's backbone (for example *Rana draytonii*).
- Median cross-validated AUC 0.97 (presence against background).
- Against MoBI's richness over California's 541,198 resolution-8 cells: Spearman rank
  correlation 0.51; 31% of MoBI's richest tenth of cells are also in this map's richest tenth
  (10% would be chance). MoBI counts every one of its species present in California, not only
  these 304, so the two are not expected to match cell for cell.

## Limits

Public records only, much sparser and coarser than Natural Heritage data; predictors at
resolution 8 (about 0.7 km²) rather than MoBI's 30 m and 330 m; no expert review; river
species modeled on land cells rather than stream reaches. Treat it as a demonstration of what
open data and on-demand models can do, and where better monitoring data would change it.

## License

Model outputs CC BY 4.0. GBIF records keep their own licenses; MoBI itself is CC BY-NC 4.0
and is not redistributed here. Code: disturbance-explorer/open-mobi (BSD 2-Clause).
