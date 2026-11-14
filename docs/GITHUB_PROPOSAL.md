## Proposed indicator

**Building-point exposure to modelled extreme-heat hazard (WBGT return periods)**

Count distinct latest-release Overture building records whose declared point-on-surface samples fall in medium or high World Bank/VITO WBGT hazard cells. Report counts, assessed-frame percentages, high-only results, every class, unknown coverage and identified-frame missingness bounds.

**Forge prospect:** `pi-1057ea4f934b286c761203194c2c6b8885d08a0feaedf13ff321a1dc66fc3dda` — **needs_review**  
[Forge prospective indicators](https://forge.building-insights.org/indicators?indicator_category=prospective)  
**Forge work session:** `035fa6f0-dfde-4891-ac86-491cc5e4ac8c`

This issue records the user's new-indicator proposal and a bounded feasibility pilot. It is hosted here for comparison with 6.1.5. It does not change current 6.1.5 methods/results, adopt a portfolio item or provision a new canonical repository.

## Definition and source-rule adaptation

Pin Overture **2026-10-21.0**, verified as latest in official STAC on 14 November 2026. Use `theme=buildings/type=building`, exclude `building_part`, and count unique nonempty GERS IDs. Preserve geometry and feature-level source lineage. Quarantine conflicting IDs and unsupported geometry as unknown in global development; the bounded extractor aborts on these conditions.

The original World Bank rasters are continuous WBGT intensities, not binary polygons. Sample the containing original cell using the actual raster affine transform. Apply the VITO report's Table 2 sequential rule:

| Order | Condition | Class |
|---|---|---|
| 1 | RP5 WBGT >32 C | High |
| 2 | Otherwise RP20 WBGT >28 C | Medium |
| 3 | Otherwise RP100 WBGT >25 C | Low |
| 4 | Otherwise | Very low |

This is a proposed **point-level adaptation**. The report's original final map assigns the maximum hazard level within each ADM2; point-to-cell sampling uses a different aggregation.

Let N be identified unique IDs, V jointly assessed IDs, U=N−V and H the medium-or-high count. Publish H, 100H/V, coverage 100V/N and identified-frame missingness bounds [100H/N,100(H+U)/N]. Percentages are null when the relevant denominator is zero. Bounds exclude omitted buildings and climate-model error. Each building ID contributes one count; no population/floorspace weights or composite scaling are introduced.

## Relationship to existing 6.1.5

The current repository card reports average share of days in locally defined ERA5 heat spells per assessed building footprint. It uses calendar-day P90 thresholds and a minimum three-day duration. The proposal measures historical WBGT return-level hazard screening, a different heat quantity and temporal estimand. Canonical 6.1.5 has a broad outdoor-heat exposure remit, so **separate indicator versus methodological supplement requires review**. Forge's lexical comparison identifies 6.1.5 as related and does not establish uniqueness.

Outdoor cell assignment does not establish indoor heat, actual damage, health outcomes, population exposure or complete physical-building-stock coverage.

## Executed source inspection

All three original GeoTIFFs were downloaded and fingerprinted. They share EPSG:4326, 4320×2160 cells, 0.08333-degree spacing, float32 values and the same affine grid. Underlying ERA-Interim climate support is approximately 0.75 degrees (~75 km), terrain-adjusted to the delivered grid (~10 km near the equator).

Each raster has **7,036,284 exact-zero cells**, while no pixel equals declared NoData −99999. Zero semantics remain unverified; zero samples are conservatively unknown. The 2,294,916 jointly positive cells have ordered return levels RP5 ≤ RP20 ≤ RP100.

**Baseline conflict:** the catalog says 1980–2009; the linked 2017 technical report states 1981–2010. Preserve both and resolve before verified temporal labelling. Download/update dates do not establish a recent climate baseline.

| File | SHA-256 |
|---|---|
| GLB_HS_RP5.tif | `99b9fb8d7643656d919b022b11489cf22902498ede5af95a5e375096ecea4ca2` |
| GLB_HS_RP20.tif | `c3a1f61fdd5faad47fbfe9da6d23fde19d98d5cb145bc732208fda989d856a9f` |
| GLB_HS_RP100.tif | `e3e0fd785b00fa36b7064bb35a73c464d73bda973470f465f42201711bf2824a` |
| Linked VITO report | `621579d7225bb4173d85193e2fa1f48708879068d6987eed659f7ef35bb12c4d` |

## Bounded pilot

Purposive Singapore AOI: longitude **[103.84,103.86)**, latitude **[1.28,1.30)**. The selected official STAC partition returned 2,909 bbox candidates; point-on-surface selection retained **2,831 unique IDs**.

| Output | Count |
|---|---:|
| Assessed / identified | 2,831 / 2,831 |
| Medium hazard | 2,831 |
| High hazard | 0 |
| Unknown | 0 |
| Medium-or-high share among assessed | 100% |

All selected points share **one heat cell**: RP5 29.4680004 C; RP20 29.8500004 C; RP100 30.1289997 C. Centroid sensitivity on the same IDs gives the same classes. Four software tests passed, covering strict threshold equality/precedence, unknown values, raster masks/out-of-grid sampling, duplicate counts and conflicting-ID failure. A separate affine-inversion/NumPy reference reproduces every pilot sample and class.

These are engineering consistency checks for this rectangle. **No national/global building overlay, independent physical validation or geographic representativeness is claimed.** The complete remote 525,861,354-byte partition was not hashed; the STAC item, extracted CSVs, geometry hashes and lineage are retained locally.

Pilot summary SHA-256: `f202616b6c86a19605c0d0e70a87663c1852a5073891be7186ab4731bd0c9da0`  
Independent-check receipt SHA-256: `d12e108b154ff360d926ee11e453e9b6f69190c61864b4d50d308a1f0791647c`

## BIT ten-step development record

1. Define mapped-building spatial exposure, intended screening use, units and separate building/climate/reporting supports.
2. Pin input versions, retain lineage/checksums, and resolve climate-baseline and zero-mask semantics.
3. Keep unknown coverage, assessed denominators and identified-frame bounds; inventory omissions remain unbounded.
4. Check identities, grid alignment, return-level order and count conservation. Multivariate reduction is inapplicable.
5. Retain counts and interpretable percentages; no score normalization.
6. One unique building record, one count; no composite weights.
7. Publish class counts and medium-or-high share; pin national boundaries and retain unassigned records.
8. Extend evaluation to coastal, island, mountain, threshold-boundary and multi-cell AOIs; compare point methods, direct RP/threshold panels and supported reporting boundaries. Physical reference assessment remains pending. Predictive CV is inapplicable to this deterministic overlay.
9. Present dates, native climate support, coverage, unknowns and supported interpretation beside each result.
10. Compare with 6.1.5 heat-spell burden, 6.1.4 surface UHI and 6.1.3 flood exposure using reconciled frames; no composite or validated causal relationship is adopted.

The local workspace contains the full Indicator Card, proposal JSON, source-inspection receipts, executable CSV overlay, pinned Overture pilot extractor and checks. These files are uncommitted. Global development should scan pinned Overture partitions, deduplicate across partitions/tile edges, aggregate building IDs by heat cell and reporting geography, and retain conservation/quarantine receipts. No new repository was provisioned.

## Sources

- [World Bank dataset catalog](https://datacatalog.worldbank.org/search/dataset/0040194/global-extreme-heat-hazard)
- [VITO report, sections 2.1–2.2.4 and Table 2](https://datacatalogfiles.worldbank.org/ddh-published/0040194/DR0087127/VITO%20-%20Extreme%20heat%20Final_report_v2.pdf)
- [Official Overture release catalog](https://stac.overturemaps.org/catalog.json)
- [Pinned Overture building collection](https://stac.overturemaps.org/2026-10-21.0/buildings/building/collection.json)
- [Pilot STAC item](https://stac.overturemaps.org/2026-10-21.0/buildings/building/00339/00339.json)
- [October release notes](https://docs.overturemaps.org/blog/2026/10/21/release-notes/)
- [Current 6.1.5 card](https://github.com/Building-Insights-Together/indicator-6.1.5-extreme-heat/blob/main/docs/INDICATOR_CARD.md)

