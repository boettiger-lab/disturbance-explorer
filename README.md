# Disturbance Explorer

A demonstration of what a biodiversity data commons makes possible: linking disturbance records with habitat, species ranges, protected areas and the communities around them, so a researcher can ask what changed, where, when, and for which organisms. The first disturbance is wildfire and the first region is California. Every dataset is indexed to the global H3 grid and queried in place, so other regions and other disturbances such as drought, heat and flood are new configuration rather than new code.

**Live:** <https://disturbance.nrp-nautilus.io>

The app is a [GLEN](https://github.com/SchmidtDSE/glen) v5 configuration: `index.html`, `layers-input.json`, `system-prompt.md`, the SQL under `sql/` and the manifests under `k8s/`. glen is pinned to the v5.0.0 release. Move every `glen@` reference in `index.html` and `layers-input.json` together.

## Tabs

- **Explore.** The analysis as fixed, reviewable SQL, for one subject at a time.
- **View.** CAL FIRE perimeters with a fire-year slider, MTBS perimeters, FPA-FOD ignitions, wildfire hazard potential, CWHR habitat types, SGCN ranges, SGCN range richness (species per H3 cell, prebuilt from the CDFW ranges; see `sgcn-richness/`), NatureServe's imperiled-species richness (MoBI), LANDFIRE 2024 vegetation type, condition class and surface fuels, Annual NLCD land cover by year (1985–2025), NHD perennial streams and rivers, 30x30 conserved areas, CalEnviroScreen 5.0, census tracts and counties.
- **Species models.** glen's SDM plugin: fit a species distribution model from GBIF records or uploaded points (eDNA, acoustic or camera detections) on the hexsdm server, to show how new monitoring data changes the picture.
- **Chat.** An agent with the same data and the report's subjects. It can also read the Fish and Wildlife Service's listing rule and latest 5-year review for each of the 291 species listed in California, with each passage that mentions fire coded for whether the Service finds fire a threat and in which direction (see `esa-text/`). It quotes the passages and can ask new questions of them with a decision model.

## Subjects on the Explore tab

| Kind | Chosen by | What the report covers |
|---|---|---|
| California | default | Every California fire in the year window |
| One fire | type a name to find it among all 23,317 California perimeters, or click a perimeter while One fire is chosen | That fire alone; the window does not apply |
| Species | search the SWAP 2025 SGCN by name | Fires in the window within the species' range, and a section on the range's fire history since 1950 |
| Counties | list or map | Fires in the window within the county |
| Your area | draw or upload GeoJSON | Fires in the window within the area |

The fire-year control (1950–2025, default 2020–2025) sets `{{YEARS_MIN}}` and `{{YEARS_MAX}}`. The `{{FIRES}}` token (`sql/tokens/fires.sql`) gives every section the same fire cells, so all sections describe the same fires.

## Sections

1. **Fires.** Count, burned acres, ground burned more than once, acres by year and by cause, the largest fires. For one fire: its dates, cause and agency.
2. **Burn severity.** MTBS severity classes on each burned cell in the year it burned, and the share of burned ground MTBS mapped.
3. **Habitats burned.** CWHR wildlife-habitat types (about 60 classes) on burned ground.
4. **Vegetation and fuels.** LANDFIRE 2024 on burned ground: vegetation physiognomy (forest, shrub and herbaceous, exotic grasses and forbs) and departure from the historical fire regime (Vegetation Condition Class). For counties, species ranges and drawn areas, surface fuel groups (40 Scott and Burgan models) on ground with no fire perimeter since 1950, beside the ground burned in the window. LANDFIRE updates for disturbance, so for older fires it shows what the burned ground has become.
5. **Land cover since the fire.** Annual NLCD (1985–2025) on burned ground: the share that was forest in the last map year before its fire, the share that is forest in 2025, and what the lost forest is mapped as now. Fires before 1986 and in 2025 are left out.
6. **Biodiversity importance.** NatureServe's Map of Biodiversity Importance (MoBI; Hamilton et al. 2022, doi:10.1002/eap.2534) on burned ground: imperiled species per cell (area-weighted mean), the share of burned ground in California's richest tenth of cells (8 or more species), and acres by richness class. MoBI models 2,216 G1–G2 or ESA-listed species; 304 of them are also California SGCN. Its per-species models are not public, only the richness layer.
7. **Species of Greatest Conservation Need.** Each SGCN range the fires reached: share of range burned, share of range in 30x30, and share of its burned ground that is unprotected.
8. **Species range** (species only). Range size, share in 30x30, share burned since 1950 and since 2015, and acres burned by decade.
9. **Conserved land.** Burned ground in GAP 1–2, GAP 3–4 and non-conserved land.
10. **Communities.** Census tracts burned into, their population, and the share of burned ground in CalEnviroScreen disadvantaged tracts.
11. **Fire records.** The same fires in CAL FIRE, MTBS, FIRED, FPA-FOD and ICS-209-PLUS (structures destroyed, fatalities, evacuations).

## Testing the SQL

`scripts/fill-sql.py` prints a report query with its tokens filled as glen fills them:

```bash
python3 scripts/fill-sql.py fire 2879 severity/severity          # the Camp Fire
python3 scripts/fill-sql.py species 'Strix occidentalis occidentalis' range/summary
python3 scripts/fill-sql.py region CA species/sgcn 2020 2025
```

Run the output on the duckdb-geo MCP server, the one the app uses, not in a local DuckDB: statewide H3 joins take gigabytes.

Checked so far:

- **Camp Fire (2018).** Every section returns rows. 153,248 burned acres against 153,336 published; 10% high severity; 114 SGCN ranges reached; ICS-209-PLUS gives 18,804 structures destroyed, the published figure.
- **California spotted owl range.** 16.4M acres; 26% in 30x30; 53% burned since 1950, 29% since 2015.
- **California, 2020–2025, SGCN.** Butano Ridge Cypress (federally threatened, state endangered) had 88% of its range burned, 94% of it outside 30x30.

## Deployment

The Deployment `disturbance-explorer` runs in the NRP `biodiversity` namespace. Its init container clones this repo's `main` and glen-template's shared nginx snippets (`nginx-v2`, by commit). nginx relays `/api/mcp` to the shared duckdb-geo server, `/api/llm/` to open-llm-proxy `/api/sdm` to the hexsdm server and `/api/text` to this app's text server (`k8s/text-query.yaml`), each with this app's key, so the browser holds none.

```bash
kubectl apply -f k8s/
kubectl rollout restart deployment/disturbance-explorer -n biodiversity    # after pushing to main
kubectl rollout status  deployment/disturbance-explorer -n biodiversity
```

Keys the Deployment reads, all in `biodiversity`:

| Secret | Key | Used for |
|---|---|---|
| `duckdb-mcp-auth` | `MCP_AUTH_TOKEN` | `/api/mcp` (shared by the lab's public apps) |
| `open-llm-proxy-app-keys` | `disturbance-explorer` | `/api/llm/`, public tier; the same key must be in the proxy's `open-llm-proxy-client-keys` |
| `sdm-mcp-tokens` | `disturbance-explorer` | `/api/sdm`; the hexsdm server reads its tokens at start-up, so it needs a restart after a key is added |
| `disturbance-text-query-auth` | `token` | `/api/text`; the text server mounts the same Secret as its caller token |

The text server reads `disturbance-text-query`: `decision-token` is the OpenRouter key for Jev, and `kev-token` is the key for Kev, a free fallback.

## Open questions

- **Two year sliders.** The report's range control and the perimeter layer's slider are separate. `param_filters` matches values, not ranges, so glen needs a range `param_filter`, or the agent keeps the two in step.
- **A monitoring example.** A sample file of survey detections to upload beside GBIF records would demonstrate the monitoring story.
- **Slow species queries.** The SGCN table, counts and taxon chart each run the same 15–60 s query. One query feeding a custom card, or a published rollup of ranges by H3 cell, would cut that.
- **Reburn.** Overlapping perimeters within one complex count as reburn, so the reburned figure is an upper bound.
- **From a fire to a species.** A species in a fire's table cannot yet open that species' report with a click; the agent can.
- **Other regions.** The fire, severity, habitat and protection queries name California datasets (CAL FIRE, CWHR, SWAP, the 30x30 inventory). National equivalents (MTBS, LANDFIRE, PAD-US, NatureServe or IUCN ranges) would let a region be a config choice.
