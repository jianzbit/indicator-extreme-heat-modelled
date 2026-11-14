# Country exposure map

Interactive presentation of the completed, audited national results from data commit `9479ad87bf902600f091ce802e74e3b849a068e5`. This map adds no computation to the global exposure run. It defaults to medium-or-high hazard as a percentage of **all identified mapped building records, including unknowns**, with Singapore selected. Controls change the class, count/share display and selected country. Unknown heat coverage remains a separate class. PSE has a null result because the calculation boundary is missing.

The map displays the 195-country national roster (194 computed), not the supplementary territory table. Its 177-feature display geometry is `@d3-maps/atlas@1.0.0` countries-110m, built from Natural Earth and projected using D3 Equal Earth. Two legacy display IDs are explicitly normalized: `SDS → SSD` (S. Sudan) and `PSX → PSE` (Palestine). After these aliases, ISO3 is joined directly. There are 166 matching national polygons, including null PSE; 29 small countries use locator points computed on their original Overture territorial geometry. A marker represents the country, not a building location or an inferred local heat value. A native country selector keeps every national result accessible.

Display polygons are simplified and may differ from Overture boundaries. **All counts and class assignments continue to use the original pinned Overture geometry.** Neither display geography nor national percentages imply uniform heat across a country. Grey shapes are outside the 195-country display scope; hatching denotes absent national results. Geographic diagnostics (5,291,271 unassigned and 2,877 ambiguous records) are outside the country map and remain in the global totals. They differ from heat-class unknowns. Supplemental country/territory outputs remain in the complete CSV.

The figure is a historical modelled outdoor heat exposure summary of mapped records. Source-period disagreement, exact-zero raster semantics, physical stock completeness and scientific review remain unresolved as in the indicator card. No BIT migration or scientific approval is claimed.

Rebuild the conversation fragment with the retained original boundaries from the private result archive:

```sh
python scripts/build_country_map.py /absolute/path/global-building-heat.html
```

The builder embeds the complete display topology and national values, recomputes every class share, checks conservation, and writes `map-audit.json`. No data API requests occur in the fragment. Static runtime libraries are D3 7.9.0 and topojson-client 3.1.0 from version-pinned jsDelivr paths. The preview was inspected at 736px and 320px content widths in light/dark mode; browser checks cover changed map fills, count legends, click/selector agreement, Singapore unknowns, PSE null/hatching and zero runtime errors. See `browser-audit.json`. Preview imagery is local QA, not a separately published site.

Display source: <https://esm.sh/@d3-maps/atlas@1.0.0/world/countries/countries-110m>. The package declares MIT licensing and Natural Earth sourcing; the original license is retained beside the topology.

Forge map session: `72540ddd-edef-40a4-9939-da3e7f1983fc`. The private personal repository is outside Forge's tracked registry, as documented in `docs/PROVENANCE.md`; the session reference does not assert code consultation or scientific approval.
