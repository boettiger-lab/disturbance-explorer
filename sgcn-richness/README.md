# California SWAP 2025 SGCN range richness

Richness of California's Species of Greatest Conservation Need (SGCN): for each H3 resolution 8 cell (about 0.74 km²), the number of SGCN species whose range, as mapped by the California Department of Fish and Wildlife for the State Wildlife Action Plan 2025, touches the cell. Built from the swap-2025-sgcn-ranges collection: 1,253 species with a range map, leaving out the 183 recorded as 'No Range', whose shared placeholder polygon in the Pacific is not a range. Counts are also given by taxonomic group and for listed species (state or federally Endangered or Threatened, or a State Rare Plant).

A range is counted in every resolution 8 cell it touches, so a range that only grazes a cell counts there in full. Ranges are extents of occurrence, not habitat maps: a cell's count is the number of SGCN species that may occur there. Marine and shoreline ranges are included, so cells reach offshore.

The PMTiles draw one H3 resolution per zoom band (resolution 5 to zoom 6, 6 at zooms 7-8, 7 at zoom 9, 8 from zoom 10). A coarser cell carries the mean of the resolution 8 cells under it, rounded to one decimal, and their maximum as richness_max, so the colour scale means the same at every zoom. Use the hex parquet for analysis.

## Files

| Asset | Format | Location |
|---|---|---|
| Hex tiles | PMTiles, source layer `sgcn-richness` | `https://s3-west.nrp-nautilus.io/public-swap/california/swap-2025/sgcn-richness.pmtiles` |
| Per-cell richness | H3 hex parquet, resolution 8 | `https://s3-west.nrp-nautilus.io/public-swap/california/swap-2025/sgcn-richness/hex/h0=*/data_0.parquet` |

## Columns

| Column | Meaning |
|---|---|
| `h8` | H3 resolution 8 cell (native resolution) |
| `richness` | Number of SGCN species whose CDFW range touches the cell |
| `listed` | Of those, species that are state or federally Endangered or Threatened, or a State Rare Plant |
| `plants` | Of those, plants |
| `invertebrates` | Of those, invertebrates |
| `birds` | Of those, birds |
| `mammals` | Of those, mammals |
| `fish` | Of those, fish |
| `amphibians` | Of those, amphibians |
| `reptiles` | Of those, reptiles |
| `h7` | Parent cell at resolution 7 |
| `h6` | Parent cell at resolution 6 |
| `h5` | Parent cell at resolution 5 |
| `h0` | Parent cell at resolution 0 (partition key) |

## Example

```sql
-- mean SGCN richness over a set of res-8 cells, and the richest cell
SELECT AVG(richness), MAX(richness)
FROM read_parquet('https://s3-west.nrp-nautilus.io/public-swap/california/swap-2025/sgcn-richness/hex/h0=*/data_0.parquet')
WHERE h8 IN (...);
```

## Source and license

Derived from the California Department of Fish and Wildlife's SWAP 2025 SGCN ranges (CC BY 4.0), as published in
`https://s3-west.nrp-nautilus.io/public-swap/california/swap-2025/sgcn-ranges/`. This derived dataset is CC BY 4.0. Cite CDFW as the source of the ranges.

Built by `sgcn-richness/build.py` in https://github.com/boettiger-lab/disturbance-explorer.
