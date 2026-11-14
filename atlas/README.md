# Building Heat Atlas

English presentation atlas for the completed indicator. It combines audited global country totals, the worldwide native WBGT hazard grid, same-release Overture preview footprints, original building points loaded by neighbourhood window in any country, and the complete retained Singapore frame. It supports zoom/pan, country and city navigation, full-screen presentation, selected-record inspection/export, shareable camera URLs, and English-first basemap labels.

Country statistics retain the original 195-row roster, including null PSE; window results do not recompute country membership or national totals. The grey official MVT footprints are inspection previews, not a statistical frame. Original-point requests read full unclipped GeoParquet geometries and use JSTS InteriorPointArea, independently checked against Shapely/GEOS. They are not tile centroids. Geometry filtering and original point-in-window selection use the same valid polygon scope, with explicit half-open viewport edges and no sampling. Native class lookup preserves zero/unverified, missing and nonmonotonic samples as unknown.

Global point requests start at neighbourhood zoom (z≥15 and window≤16 km²), read matching source fragments by HTTP ranges, and stop rather than download complete objects when ranges are unsupported. Limits are 96MB per request, 12 fragments and250,000 candidate polygons. A failure is displayed; another release is never silently substituted. Preview/Parquet sources are external, release-pinned and subject to retention/availability. S3 response headers currently indicate a60-day retention rule. This is a private research demonstration, not a commitment to a permanent production tile service.

The native heat grid is4320×2160,0.08333° per cell. Overview heat tiles use nearest-neighbour projection; neighbourhoods draw exact native-cell bounds. WBGT inspection retains original Float32 source values. Free zoom adds no heat-data resolution. The historical climate-baseline disagreement and exact-zero interpretation remain unresolved; no physical stock completeness or scientific approval is claimed.

The hosted version is owner-private. The standalone HTML embeds global country results, heat classes/reasons, all235,731 original Singapore IDs/coordinates/cells, map/point workers and all three native WBGT arrays. It opens without a server. Other-country original points and external footprint previews still need internet. The standalone file disables the online street basemap and keeps embedded display geometry. Offline output is generated under `atlas/output/` and ignored by Git; hashes are retained in `results/atlas/build-audit.json`.

Reproduction requires the retained global input rasters/boundaries/manifests and Singapore source export. Install the pinned npm lock into `data/atlas-deps`, then run:

```sh
python scripts/build_atlas_data.py
node atlas/build.mjs
python -m http.server 8787 --directory data/atlas-heat-site/dist
```

Source files are `src/index.html`, `src/style.css`, `src/app.js` and the separate source-native point worker/engine. `package.json` / `package-lock.json` pin the tested libraries. Vendor snapshots retain the public-domain Natural Earth navigation coordinates and the OpenFreeMap Positron display style. Only display names/styles are localized; scientific results are unchanged. English labels prefer `name:en`, then `name_en`, Latin, then native fallback. Shared URLs retain camera, country and indicator metric across reloads.

Audits are under `results/atlas/`: immutable source hashes and complete embedded point roundtrip, 5,030 independent geometry/cell parity cases, and complete native window comparisons in multiple countries. Forge work session: `9ff1e6b4-481f-43df-8496-7615c751d165`. GitHub remains the user's private staging repository; there is no BIT migration or Forge code/scientific approval assertion.
