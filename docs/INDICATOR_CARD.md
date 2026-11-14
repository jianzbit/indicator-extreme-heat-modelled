# Building-point exposure to modelled extreme-heat hazard

BIT-INDICATOR-CARD v1 - complete global mapped-frame research output v0.3, 14 November 2026.

Prepared for Jian Zheng. The original Forge prospect `pi-1057ea4f934b286c761203194c2c6b8885d08a0feaedf13ff321a1dc66fc3dda` was adopted, following the user's explicit direction, as independent research indicator `p-1057ea4f934b286c7612`. Global computation and export accounting are complete; independent physical validation and stock completeness remain unestablished. The original proposal/pilot session was `035fa6f0-dfde-4891-ac86-491cc5e4ac8c`; the completed global execution uses session `bb458783-1acc-427e-a638-190fbbe7b1c8`.

Development and results belong in the user's [private personal repository](https://github.com/jianzbit/indicator-extreme-heat-modelled) pending review and later BIT migration. Forge's provisioned BIT repository remains an empty placeholder. The global implementation, identity/country accounting, output schema and compute limits are documented in `GLOBAL_RUN_SPEC.md`.

[GitHub proposal issue #12](https://github.com/Building-Insights-Together/indicator-6.1.5-extreme-heat/issues/12) links the proposal, source inspection and bounded pilot for review.

## Completed global output

All 512 Overture fragments and 2,533,842,612 records were processed. Exact global identity resolution found the same number of unique GERS IDs, with no duplicates or identity conflicts. The independent audit checked 1,273,990 country/cell/class rows against original heat bands, verified all source/bucket receipts and export hashes, and recomputed country counts, percentages and bounds. Computation took approximately 7.75 hours on the free-plan-compatible worker; it shut down after output transfer.

| Heat hazard class | Unique mapped records, including geographic diagnostics |
|---|---:|
| High | 664,879,818 |
| Medium | 1,053,421,598 |
| Low | 568,841,416 |
| Very low | 246,574,688 |
| Unknown | 125,092 |

The 195-country roster has 194 computed national frames; PSE is null because its source boundary is missing. Twenty-five additional territories and three geographic diagnostic groups are supplementary. Geographic uncertainty is separate from heat unknowns: 5,291,271 records are unassigned to a country and 2,877 have ambiguous country membership. These remain in the conserved global frame. [National tables and complete result report](../results/global/README.md).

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
| Reporting geography | Complete global identified frame and national breakdown using 219 same-release territorial country polygons | Each point is assigned to one country or an explicit ambiguous/unassigned/unlocated group. PSE lacks a matching boundary and has null national estimates. |

The report describes annual maxima of three-day running-mean daily maximum simplified WBGT, fitted with a GEV distribution. Its return levels are hazard intensities associated with 5-, 20- and 100-year return periods. They are not observed annual heat-spell-day counts or future calendar-year scenarios.

Use the original affine transform and containing cell. No bilinear interpolation, raster upsampling or nearest-land substitution is used. The global engine preserves source geometry SHA-256 fingerprints in its working identity ledger, and source-file/consumed-batch hashes in the retained receipts. Unsupported/invalid geometry and conflicting identities route to explicit unknown states; conflicting country identities are ambiguous. Missing IDs fail completion accounting. The earlier bounded extractor aborts on unsupported geometry rather than repairing it.

## Hazard classification and aggregation

Apply the report's Table 2 sequential rule at the sampled cell:

| Order | Condition | Assigned class |
|---|---|---|
| 1 | WBGT RP5 **>32 C** | High |
| 2 | Otherwise, WBGT RP20 **>28 C** | Medium |
| 3 | Otherwise, WBGT RP100 **>25 C** | Low |
| 4 | Otherwise | Very low |

This is a point-level research adaptation. The report's original map assigns the maximum hazard class across an ADM2 region; this implementation samples the cell containing each building point. These aggregation rules answer different questions.

Let N be identified unique building IDs, V jointly assessed IDs, U = N - V, and H the count in medium or high cells. Publish H and `100 H / V`, with null percentage when V = 0. Publish `100 V / N` coverage, and identified-frame missingness bounds `[100 H / N, 100 (H + U) / N]`. These bounds express missing classification among identified records; they do not bound unrecorded physical buildings or climate-model error. High-only counts and all class counts accompany the primary measure.

No composite weights, score normalization, PCA or fitted predictive model are used. Each identified building record contributes one count. The historical pilot reports direct threshold panels for 25, 28 and 32 C at each return period; they are sensitivity summaries, not probabilities across scenarios. The completed global release exports the sequential four-class rule and unknowns; a full global threshold-panel sensitivity remains additional work.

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
| 1. Framework | Defined spatial outdoor hazard exposure, mapped-record population, units, intended use and separate building/climate/reporting supports. Independent research adoption is recorded; stakeholder and scientific review remain pending. |
| 2. Data | Pinned latest verified Overture release and fingerprinted original heat binaries. Baseline years conflict; zero semantics remain unresolved. |
| 3. Missingness | Explicit unknown categories, assessed denominator, coverage and identified-frame bounds; no filling. Physical inventory omissions remain unbounded. |
| 4. Structure | Single direct measure; multivariate reduction inapplicable. All global IDs, source rows, country/class/cell counts and input/output hashes reconciled. Ten software checks and complete independent export audit passed. These are engineering checks, not physical validation. |
| 5. Normalization | Raw counts and interpretable percentages; no score scaling. |
| 6. Weighting | One mapped building ID, one count. No area, floor area or population weight. |
| 7. Aggregation | Global identity resolution and mutually exclusive country allocation completed. Separate classes, identified/assessed shares, unknown coverage and bounds are exported. Missing boundaries remain null. |
| 8. Sensitivity and evaluation | Centroid pilot and independent array lookup passed. Broader coastal, island, mountain, threshold-boundary and multi-cell pilots pending. Compare point methods and direct threshold panels; evaluate alternate supported reporting boundaries. Independent physical reference assessment pending. Predictive CV is inapplicable to this deterministic overlay. Arbitrary Monte Carlo assumptions would not establish a defensible uncertainty distribution. |
| 9. Presentation | Publish counts, shares, coverage, unknowns, dates and native climate support together. Show missing areas explicitly. Do not present model-cell assignment as independent building-temperature measurement. |
| 10. Relationships | 6.1.5 currently measures locally defined ERA5 spell-day share. 6.1.4 measures relative surface UHI intensity. 6.1.3 uses modelled flood exposure. Proposed complements require aligned frames before comparison or combination; no composite or causal relationship is adopted. |

Global scaling processed every pinned partition once, resolved identities across all fragments, streamed 16 compact identity aggregates through native SQL and exported country/source-cell totals. Full source/bucket and country/class conservation passed. The retained private archive includes original country geometry, compact aggregates and computation receipts; temporary per-building ledgers are working data rather than a promised permanent original-source archive. Broader sensitivity, source clarification and independent reference assessment remain scientific-review work.

## Reproduction and evidence

Install `requirements.txt` into a local virtual environment. With the retained original source files and STAC item, run:

```bash
.venv/bin/python scripts/pilot_extract.py
.venv/bin/python scripts/heat_overlay.py --points data/pilot/point-on-surface.csv --out-dir results/new-point-run --scope-label 'Singapore purposive AOI; Overture 2026-10-21.0'
.venv/bin/python scripts/heat_overlay.py --points data/pilot/centroid.csv --out-dir results/new-centroid-run --scope-label 'Centroid sensitivity on identical pilot IDs'
.venv/bin/python -m unittest discover -s scripts -p 'test_*.py' -v
```

`scripts/pilot_extract.py` requires public network access; the scalar overlay runs locally. Use a fresh output directory. The completed global research implementation is `scripts/global_wbgt.py`; the low-memory command and full independent export audit are described in the repository README. The complete result files and receipts are under `results/global`. Historical proposal and pilot records retain their original scope. Physical accuracy, inventory completeness and production/publication approval remain unestablished.

Sources: [World Bank catalog](https://datacatalog.worldbank.org/search/dataset/0040194/global-extreme-heat-hazard), [VITO report, sections 2.1-2.2.4 and Table 2](https://datacatalogfiles.worldbank.org/ddh-published/0040194/DR0087127/VITO%20-%20Extreme%20heat%20Final_report_v2.pdf), [Overture release catalog](https://stac.overturemaps.org/catalog.json), [pinned building collection](https://stac.overturemaps.org/2026-10-21.0/buildings/building/collection.json), [October release notes](https://docs.overturemaps.org/blog/2026/10/21/release-notes/), [Overture attribution](https://docs.overturemaps.org/attribution/), [current 6.1.5 card](https://github.com/Building-Insights-Together/indicator-6.1.5-extreme-heat/blob/main/docs/INDICATOR_CARD.md), [Forge process](https://forge.building-insights.org/library/indicators/process).

## Atlas return-period comparison views

The atlas also offers RP5,RP20 andRP100 comparison views, added in Forge session `e009a200-c7f1-4c03-9e85-c1b1d57f7107`. At each single return period, WBGT is grouped into >32°C, >28–≤32°C, >25–≤28°C and≤25°C, plus the original joint unknown mask. These are **exploratory intensity bands**, separate from the primary composite indicator's source-rule adaptation. They are not an adopted replacement for the composite method or an assertion of scientific approval.

The same completed building/country/native-cell ledger supplies all scenario counts; no global building rerun or country reassignment is needed. Exact country counts and percentages are retained in `results/atlas/return-period-country-exposure.csv`, with null national coverage and unknown heat coverage preserved. Return periods refer to historical modelled annual-exceedance probabilities (20%,5%,1%), not future years or building-damage probabilities. Existing baseline and zero-value qualifications still apply.
