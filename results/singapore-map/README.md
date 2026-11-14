# Singapore building-point and native heat-cell overlay

Every **235,731** uniquely Singapore-assigned building point from Overture **2026-10-21.0** has been recovered from its original unclipped polygon and reconciled with the completed global result. No point sampling was used. All country/class totals and all **25 native-cell counts** match the audited global export exactly. The retained point-on-surface rule, unique-country assignment, original heat grid and threshold sequence are unchanged.

There are **233,784 medium** points and **1,947 unknown** points, with **zero high, low or very-low** points in the identified Singapore frame. All unknown points encounter original raster zeros whose semantics remain unverified. Zero is not asserted to mean no hazard. This is historical modelled outdoor heat exposure of mapped records; it is not a physical building-stock census, indoor temperature, observed damage or a street-scale heat model.

The interactive view contains the complete point array, 120 context heat cells, the pinned Overture Singapore/Malaysia/Indonesia display geometry, and **55 official URA Master Plan 2025 planning areas** for regional context and navigation. It supports zoom, pan, region navigation, class selection, point/grid visibility, point selection and numeric point lookup. A cell selection displays its native return-level WBGT values and Singapore building count. Native cells are **0.08333° × 0.08333°**, approximately 9.3km near the equator; no interpolation or downscaling is applied. The default main-island view contains 235,728 points; the full-territory option includes the three eastern-island points as well.

The point export retains the **original GERS building ID and full-precision coordinates**. `point_number` is the one-based spatially sorted row index used in the interactive map; it is not an Overture identifier. The embedded coordinate stream is compressed and rounded solely for plotting (at most about 0.8m in two dimensions). Its original native-cell assignment is stored separately and preserved exactly. The exported coordinates are not rounded. Visually coincident points remain distinct export records and can be selected by point number. The optional “查看完整建筑记录” action passes the selected row to the current Codex chat for source-ID lookup; it performs no data request from the map.

Files:

- `building-points.parquet` and `building-points.csv.gz`: all point numbers, GERS IDs, original longitude/latitude, native source cell, class and assessment/unknown reason.
- `native-heat-cells.json`: 120 complete source cells with bounds, class, source reason, RP5/RP20/RP100 WBGT and Singapore building counts.
- `display-basemap.geojson`: derived display FeatureCollection, with `layer` values `countries` and `planning`.
- `extraction-audit.json`: pinned source partition, manifest hashes and complete country/cell/class reconciliation.
- `display-audit.json`: every decoded coordinate/cell-index check, class reconciliation, sources, fragment hash, size and plotting precision.
- `browser-audit.json`: actual drawing and interaction checks at desktop/mobile widths and light/dark themes.

To reproduce with the retained original global boundary artifact and source manifests:

```sh
python scripts/prepare_singapore_point_map.py
python scripts/build_singapore_point_map.py /absolute/path/singapore-building-heat.html
```

For example, look up the full source identity of a selected map point:

```python
import pyarrow.parquet as pq
points = pq.read_table('results/singapore-map/building-points.parquet')
print(points.slice(29091 - 1, 1).to_pylist())
```

Display-source attribution: Contains information from **Master Plan 2025 Planning Area Boundary (No Sea)**, accessed **2026-11-14**, from **Urban Redevelopment Authority / data.gov.sg**, made available under the [Singapore Open Data Licence](https://data.gov.sg/open-data-licence). [Official dataset](https://data.gov.sg/datasets/d_2cc750190544007400b2cfd5d7f53209/view), source SHA-256 `e6ecc1743de5c39ec154a30b3b8037896fbc6c5f863e10c7dbfd77de12706c9c`. Simplification is for display only; planning areas do not change country assignment or class counts. The source may differ from current construction/reclamation. Original hazard and Overture source qualifications remain in the global indicator card and result report.

Forge session: `76b15321-871c-4e03-8ad6-b87135caefc6`. This is private presentation and engineering reconciliation of the completed indicator, not new scientific approval or BIT migration.
