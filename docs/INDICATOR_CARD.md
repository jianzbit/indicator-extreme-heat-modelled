# Building-point exposure to modelled extreme-heat hazard

BIT-INDICATOR-CARD v1 - independent research implementation v0.2, 14 November 2026.

Prepared for Jian Zheng. The original Forge prospect `pi-1057ea4f934b286c761203194c2c6b8885d08a0feaedf13ff321a1dc66fc3dda` was adopted, following the user's explicit direction, as independent research indicator `p-1057ea4f934b286c7612`. Scientific validation and global processing remain pending. The original proposal/pilot session was `035fa6f0-dfde-4891-ac86-491cc5e4ac8c`; the independent global work session is `be96fd33-7247-4527-a40d-5db4bbfce31e`.

Development and results belong in the user's [private personal repository](https://github.com/jianzbit/indicator-extreme-heat-modelled) pending review and later BIT migration. Forge's provisioned BIT repository remains an empty placeholder. The global implementation, identity/country accounting, output schema and compute limits are documented in `GLOBAL_RUN_SPEC.md`.

[GitHub proposal issue #12](https://github.com/Building-Insights-Together/indicator-6.1.5-extreme-heat/issues/12) links the proposal, source inspection and bounded pilot for review.

## Target quantity and intended use

Count distinct mapped Overture building records whose declared representative points fall in medium or high modelled WBGT hazard cells. Report the percentage among assessed records, the high-hazard count separately, all four hazard classes, unknown coverage and missingness bounds. The intended use is regional screening for further cooling-resilience and adaptation investigation. Indoor conditions, actual damage, health outcomes, population exposure and expected losses require additional evidence.

The conceptual chain is: dated mapped building inventory + historical WBGT return-level intensities -> point-to-cell assignment -> hazard class -> counts, assessed-frame percentages and coverage. The measurement unit is a building record; the climate support is a coarse model cell. The primary point is Shapely's point-on-surface. A centroid analysis is a separately labelled sensitivity on the same selected IDs.

Proposed audiences are adaptation planners, cooling programme teams and building portfolio analysts. These are intended audiences, not verified stakeholder consultations. Definition review remains with the analyst, sponsor and relevant scientific reviewer.

## Source versions and measurement boundaries

| Input | Version and source | Support and limitation |
|---|---|---|
| Buildings | Overture **2026-10-21.0**, latest verified in the official STAC on 14 November 2026; `theme=buildings/type=building` | Polygon-derived representative points; exclude `building_part`; unique GERS IDs are records, not guaranteed one-to-one physical buildings. The release notes say October buildings re-promote September data. |
| Heat | World Bank Global extreme heat hazard; original `GLB_HS_RP5.tif`, `GLB_HS_RP20.tif`, `GLB_HS_RP100.tif` | Continuous float32 WBGT values on EPSG:4326, 4320 x 2160, 0.08333-degree delivered cells. Underlying ERA-Interim inputs are approximately 0.75 degrees; terrain correction adds spatial detail without independent local climate observations. |
| Climate baseline | Catalog: 1980-2009; linked VITO 2017 report: 1981-2010 | **Unresolved source discrepancy.** Preserve both statements. Download/update dates do not establish a new climate baseline. |
| Reporting geography | Global identified frame; national breakdown proposed | Pin boundary version and roster; assign each point once and retain ambiguous/unassigned records separately. National/global overlay has not been executed. |

The report describes annual maxima of three-day running-mean daily maximum simplified WBGT, fitted with a GEV distribution. Its return levels are hazard intensities associated with 5-, 20- and 100-year return periods. They are not observed annual heat-spell-day counts or future calendar-year scenarios.

Use the original affine transform and containing cell. No bilinear interpolation, raster upsampling or nearest-land substitution is used. Record per-feature lineage and source geometry fingerprints. Unsupported/invalid geometry and conflicting identities require quarantine and an explicit unknown state in a future global implementation. The bounded pilot aborts on these conditions instead of silently repairing records.

## Hazard classification and aggregation

Apply the report's Table 2 sequential rule at the sampled cell:

| Order | Condition | Assigned class |
|---|---|---|
| 1 | WBGT RP5 **>32 C** | High |
| 2 | Otherwise, WBGT RP20 **>28 C** | Medium |
| 3 | Otherwise, WBGT RP100 **>25 C** | Low |
| 4 | Otherwise | Very low |

This is a proposed point-level adaptation. The report's original map assigns the maximum hazard class across an ADM2 region; this pilot samples the cell containing each building point. These aggregation rules answer different questions.

Let N be identified unique building IDs, V jointly assessed IDs, U = N - V, and H the count in medium or high cells. Publish H and `100 H / V`, with null percentage when V = 0. Publish `100 V / N` coverage, and identified-frame missingness bounds `[100 H / N, 100 (H + U) / N]`. These bounds express missing classification among identified records; they do not bound unrecorded physical buildings or climate-model error. High-only counts and all class counts accompany the primary measure.

No composite weights, score normalization, PCA or fitted predictive model are used. Each identified building record contributes one count. Direct threshold panels for 25, 28 and 32 C at each return period are reported among the same jointly assessed IDs; they are sensitivity summaries, not probabilities across scenarios.

## Source inspection and missing values

All three downloaded rasters share an identical grid. Each has 9,331,200 cells, including 7,036,284 exact zeros, and no cell equal to its declared -99999 NoData value. There are 2,294,916 jointly positive cells; their return levels are ordered RP5 <= RP20 <= RP100. The meaning of exact zero is unverified. Zero samples remain **unknown** under this conservative exploratory policy. These grid-cell counts are not building counts.

Missing coordinates, out-of-grid samples, masked NoData, nonfinite values and nonmonotonic return levels also remain unknown. Missing IDs and conflicting coordinates abort the CSV prototype. Exact repeated ID/coordinate rows are counted once. The geometry extractor also verifies source geometry and lineage consistency before deduplication.

World Bank licensing is listed as CC BY 4.0. The pinned Overture building collection lists ODbL-1.0. Preserve source lineage and the applicable attribution and redistribution obligations when distributing data products. Original binaries remain local and are excluded from Git.

## Executed pilot and evaluation scope

The purposive Singapore rectangle is longitude [103.84, 103.86), latitude [1.28, 1.30). One official Overture partition intersects it. The bbox query returned 2,909 candidate records; point-on-surface selection retained **2,831 unique building IDs**. No source-ID repeats were found.

| Result | Point-on-surface | Centroid, identical ID frame |
|---|---:|---:|
| Identified / assessed | 2,831 / 2,831 | 2,831 / 2,831 |
| Medium / high | 2,831 / 0 | 2,831 / 0 |
| Medium-or-high percentage | 100% | 100% |
| Unknown | 0 | 0 |

All selected points share **one heat cell**: RP5 29.4680004 C, RP20 29.8500004 C, RP100 30.1289997 C. The agreement supplies a small engineering check; it gives little evidence about sensitivity near cell boundaries or across climate regimes. The pilot cannot represent Singapore nationally or any global population.

Four software tests passed: strict threshold boundaries and precedence; missing/zero/nonmonotonic values; actual synthetic raster masks, out-of-grid handling, deduplication and count conservation; conflicting-ID failure. An independent affine-inversion/NumPy lookup reproduced every pilot WBGT value and category. Centroid classifications agreed for the same selected IDs. Full remote partition bytes were not downloaded or hashed; the pinned STAC item, extracted rows and source geometry fingerprints are retained.

## BIT ten-step record and remaining work

| Step | Decision, evidence and limitation |
|---|---|
| 1. Framework | Defined spatial outdoor hazard exposure, mapped-record population, units, intended use and separate building/climate/reporting supports. Stakeholder and adoption review pending. |
| 2. Data | Pinned latest verified Overture release and fingerprinted original heat binaries. Baseline years conflict; zero semantics remain unresolved. |
| 3. Missingness | Explicit unknown categories, assessed denominator, coverage and identified-frame bounds; no filling. Physical inventory omissions remain unbounded. |
| 4. Structure | Single direct measure; multivariate reduction inapplicable. Tested ID uniqueness, grid agreement, return-level ordering and count conservation. One-cell pilot offers no broad spatial validation. |
| 5. Normalization | Raw counts and interpretable percentages; no score scaling. |
| 6. Weighting | One mapped building ID, one count. No area, floor area or population weight. |
| 7. Aggregation | Separate classes and medium-or-high count; report unknown coverage. National boundary allocation and global deduplication remain to implement. |
| 8. Sensitivity and evaluation | Centroid pilot and independent array lookup passed. Broader coastal, island, mountain, threshold-boundary and multi-cell pilots pending. Compare point methods and direct threshold panels; evaluate alternate supported reporting boundaries. Independent physical reference assessment pending. Predictive CV is inapplicable to this deterministic overlay. Arbitrary Monte Carlo assumptions would not establish a defensible uncertainty distribution. |
| 9. Presentation | Publish counts, shares, coverage, unknowns, dates and native climate support together. Show missing areas explicitly. Do not present model-cell assignment as independent building-temperature measurement. |
| 10. Relationships | 6.1.5 currently measures locally defined ERA5 spell-day share. 6.1.4 measures relative surface UHI intensity. 6.1.3 uses modelled flood exposure. Proposed complements require aligned frames before comparison or combination; no composite or causal relationship is adopted. |

Global scaling should process pinned Overture partitions once, resolve identities across partitions and tile edges, then aggregate unique points by source heat cell and reporting geography. Reuse cell classes to count buildings. Retain lineage, quarantine counts, source checksums, reporting allocation and conservation receipts. A complete global scan and national outputs remain future work, with broader pilots and source clarification informing review.

## Reproduction and evidence

Install `requirements.txt` into a local virtual environment. With the retained original source files and STAC item, run:

```bash
.venv/bin/python scripts/pilot_extract.py
.venv/bin/python scripts/heat_overlay.py --points data/pilot/point-on-surface.csv --out-dir results/new-point-run --scope-label 'Singapore purposive AOI; Overture 2026-10-21.0'
.venv/bin/python scripts/heat_overlay.py --points data/pilot/centroid.csv --out-dir results/new-centroid-run --scope-label 'Centroid sensitivity on identical pilot IDs'
.venv/bin/python -m unittest discover -s scripts -p 'test_*.py' -v
```

`scripts/pilot_extract.py` requires public network access; overlay runs locally. Use a fresh output directory. The current package is a bounded prototype, not a completed global production pipeline. `docs/proposal.json`, `results/source-inspection.json`, `results/pilot-validation.json` and `docs/receipts.json` preserve the submitted proposal, source checks and durable Forge/GitHub references.

Sources: [World Bank catalog](https://datacatalog.worldbank.org/search/dataset/0040194/global-extreme-heat-hazard), [VITO report, sections 2.1-2.2.4 and Table 2](https://datacatalogfiles.worldbank.org/ddh-published/0040194/DR0087127/VITO%20-%20Extreme%20heat%20Final_report_v2.pdf), [Overture release catalog](https://stac.overturemaps.org/catalog.json), [pinned building collection](https://stac.overturemaps.org/2026-10-21.0/buildings/building/collection.json), [October release notes](https://docs.overturemaps.org/blog/2026/10/21/release-notes/), [Overture attribution](https://docs.overturemaps.org/attribution/), [current 6.1.5 card](https://github.com/Building-Insights-Together/indicator-6.1.5-extreme-heat/blob/main/docs/INDICATOR_CARD.md), [Forge process](https://forge.building-insights.org/library/indicators/process).
