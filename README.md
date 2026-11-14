# Modelled extreme-heat building exposure proposal

This private personal development repository contains the independently adopted Forge research indicator `p-1057ea4f934b286c7612`, original input checks, an executed Singapore pilot and the checkpointed global implementation. Latest verified Overture release: **2026-10-21.0**. Heat: original World Bank/VITO WBGT 5-, 20- and 100-year return-level rasters. Review precedes any BIT migration.

The pilot selected 2,831 building records in a small rectangle; all sampled the same medium-hazard heat cell. The results have no national or global representativeness claim. No global building overlay has been run.

Current global execution status: **full scan not started**. AWS rejected the original 32-vCPU launch because the account is on the free plan. A free-plan-compatible 2-vCPU/8-GiB one-fragment benchmark is now available; upgrading is one option, not a prerequisite for all compute routes. Nine preflight checks pass. See `docs/COMPUTE_ALTERNATIVES.md` and the original launch receipt in `results/global-launch-status.json`.

- [Indicator Card and ten-step method](docs/INDICATOR_CARD.md)
- [Global run specification and national output schema](docs/GLOBAL_RUN_SPEC.md)
- [Submitted proposal](docs/proposal.json)
- [Source inspection](results/source-inspection.json)
- [Independent pilot lookup check](results/pilot-validation.json)
- [Forge and GitHub receipts](docs/receipts.json)
- [CSV overlay implementation](scripts/heat_overlay.py)
- [Pinned Overture pilot extractor](scripts/pilot_extract.py)

The catalog and technical report disagree on the historical climate baseline (1980-2009 versus 1981-2010). Exact-zero raster values have unverified semantics and are treated as unknown. These uncertainties remain visible in the proposal and output.

Create a Python 3.12 environment and install `requirements.txt`. The Indicator Card gives pilot reproduction commands. For the global run, freeze the public STAC manifests with `python scripts/prepare_global_sources.py`, then run `python scripts/global_wbgt.py --work data/global-run --workers 20`. Original downloaded inputs, per-building working ledgers and environment packages remain under ignored paths. The global task must account for all 512 fragments and all identity buckets before completion. The historical proposal/pilot receipts retain their original scope and status.
