# Modelled extreme-heat building exposure

This private personal development repository contains the independently adopted Forge research indicator `p-1057ea4f934b286c7612`, original input checks, an executed Singapore pilot and the checkpointed global implementation. Latest verified Overture release: **2026-10-21.0**. Heat: original World Bank/VITO WBGT 5-, 20- and 100-year return-level rasters. Review precedes any BIT migration.

The full global computation and independent export audit are **complete**. All **512 source fragments and 2,533,842,612 records** were processed and resolved to the same number of unique GERS IDs, with no repeated IDs or identity conflicts. The job took approximately **7 hours 45 minutes** on the eligible 2-vCPU/8-GiB worker, kept the AWS Free plan and shut down automatically.

The national table contains **195 roster rows: 194 computed country frames and null PSE estimates because its source boundary is missing**. Additional territories and geographic diagnostics are supplementary. Heat classification is unknown for 125,092 mapped records. Geographic uncertainty is separate: 5,291,271 records have no covering country and 2,877 have ambiguous country membership. These groups are conserved in the global totals.

- [National quantities, shares and unknown coverage](results/global/outputs/countries.csv)
- [Country-by-hazard-class table](results/global/outputs/country-hazard-classes.csv)
- [Global result report](results/global/README.md)
- [Independent export audit](results/global/outputs/independent-export-audit.json)
- [Compressed native-cell counts](results/global/outputs/country-cell-counts.csv.gz)
- [Country map sources, reproduction and display audit](results/map/README.md)
- [Singapore full building-point / native heat-cell overlay and point exports](results/singapore-map/README.md)
- [English global presentation atlas with source-native window points](atlas/README.md)

Singapore's national mapped frame has 235,731 records: 233,784 medium-hazard records (99.1741% of identified; 100% of assessed), 1,947 unknown (0.8259%), and zero high/low/very-low records. The original 2,831-record single-cell pilot is retained as historical engineering evidence.

- [Indicator Card and ten-step method](docs/INDICATOR_CARD.md)
- [Global run specification and national output schema](docs/GLOBAL_RUN_SPEC.md)
- [Submitted proposal](docs/proposal.json)
- [Source inspection](results/source-inspection.json)
- [Independent pilot lookup check](results/pilot-validation.json)
- [Forge and GitHub receipts](docs/receipts.json)
- [CSV overlay implementation](scripts/heat_overlay.py)
- [Pinned Overture pilot extractor](scripts/pilot_extract.py)

The catalog and technical report disagree on the historical climate baseline (1980-2009 versus 1981-2010). Exact-zero raster values have unverified semantics and are treated as unknown. These uncertainties remain visible in the proposal and output.

Create a Python 3.12 environment and install `requirements.txt`. The Indicator Card gives pilot reproduction commands. For the global run, freeze the public STAC manifests with `python scripts/prepare_global_sources.py`, then use `WBGT_DEDUP_MEMORY=2GB WBGT_DEDUP_THREADS=2 python scripts/global_wbgt.py --work data/global-run --workers 1`. `scripts/validate_global_export.py` independently audits the retained complete export. Ten software checks and the full export audit passed. These establish implementation consistency; independent physical accuracy and stock completeness remain unvalidated. The historical proposal/pilot and initial launch-refusal receipts retain their original scope.
