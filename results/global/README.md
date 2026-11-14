# Global mapped-building exposure to modelled WBGT heat hazard

Research output for independent indicator `p-1057ea4f934b286c7612`, held in the user's private repository for review. No BIT migration or scientific approval is asserted.

The complete Overture 2026-10-21.0 scan consumed **2,533,842,612 source rows** across **512 fragments**. Global identity resolution retained **2,533,842,612 unique GERS IDs**. The independent export audit passed source, identity, country/cell/class, proportion and source-raster classification checks.

| Hazard class | Globally resolved records, including geographic diagnostics |
|---|---:|
| high | 664,879,818 |
| medium | 1,053,421,598 |
| low | 568,841,416 |
| very_low | 246,574,688 |
| unknown | 125,092 |

`countries.csv` gives the 195-country roster plus supplementary territories and explicit geographic diagnostics. `country-hazard-classes.csv` gives one row per country/class. Both include identified-frame and assessed-frame percentages and unknown coverage. Missing roster boundaries: PSE. Missing boundaries have null estimates. The source-country allocation is mutually exclusive; overlapping and unassigned points are kept separately.

Original simplified-WBGT return levels are classified sequentially: RP5 >32 C high; otherwise RP20 >28 C medium; otherwise RP100 >25 C low; otherwise very low. Exact-zero or unusable samples remain unknown. This point-level adaptation differs from the source's ADM2 maximum map.

The historical climate baseline remains unresolved: the catalog states 1980-2009 and the linked report 1981-2010. This is a dated mapped-record overlay on a coarse historical model, with no independent physical-temperature, indoor-condition, damage, health or complete building-stock validation.

The full retained private archive contains original country geometry, compact identity-bucket aggregates, source receipts and logs. Its stable URI and SHA-256 are recorded in `release-manifest.json`; it contains no worker account credentials. The compressed native-cell table can be decompressed to reproduce the independently audited raw CSV hash.

Sources: [World Bank heat catalog](https://datacatalog.worldbank.org/search/dataset/0040194/global-extreme-heat-hazard) and [Overture 2026-10-21.0](https://docs.overturemaps.org/blog/2026/10/21/release-notes/). World Bank heat data: CC BY 4.0. Overture buildings: ODbL-1.0. Attribution: © OpenStreetMap contributors, Overture Maps Foundation. Retain the source notices and methodology with redistributed results.
