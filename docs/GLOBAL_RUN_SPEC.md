# Independent global WBGT building-exposure run

The user authorized an independent indicator, global latest-Overture execution and national class counts on 14 November 2026. Forge adopted research indicator `p-1057ea4f934b286c7612`. Development and results are to be held in the user's private `jianzbit/indicator-extreme-heat-modelled` repository pending review and later BIT migration. The BIT repository provisioned by Forge remains an empty placeholder. Research adoption does not establish physical validity.

## Frozen inputs and classification

Latest official STAC was checked again: Overture `2026-10-21.0`. The complete building catalog lists 512 files, **2,533,842,612 records** and 276,943,764,116 bytes across all source columns. Buildings exclude `building_part`. The eight same-release `division_area` fragments supply `subtype=country AND is_territorial=true` polygons. The main table follows the inherited 195-country roster; additional territories and geographic diagnostic groups are supplementary. Missing roster boundaries produce null estimates.

Heat sources, hashes, original affine grid, strict sequential thresholds and zero handling follow `INDICATOR_CARD.md`. High: RP5 >32 C; otherwise medium: RP20 >28 C; otherwise low: RP100 >25 C; otherwise very low. Joint missing/zero/nonfinite/nonmonotonic samples are unknown. The catalog/report historical-period discrepancy remains unresolved. Recent building coverage is overlaid on a fixed historical heat baseline.

## Global identity and country accounting

Scan every source file once, validating its actual footer and consumed row count against the pinned STAC. Hash the consumed ID/WKB Arrow batches. Compute the original unclipped footprint's point-on-surface. Invalid/empty/unsupported geometry and geometries spanning more than 180 degrees remain unlocated and unknown; no automatic repair or guessed country is applied.

Use all pinned territorial country polygons. A point covered by exactly one country has a unique country. Multiple country matches form an explicit ambiguous group. No match forms an unassigned group. Unlocated geometry is separate. These groups conserve global IDs and avoid arbitrary sovereignty decisions or duplicated national assignment.

Each original GERS UUID is normalized to its exact 16-byte identity. A 16-bucket disk ledger retains the identity, SHA-256 of original geometry, country code, source heat cell, class and sample status. Group IDs **globally across every fragment**. Exact repeats count once. Conflicting geometry/location/status for an ID produces one unknown record; multiple countries for that ID produce an ambiguous geographic record. Missing or malformed source IDs fail completion accounting rather than inventing an identity.

Country totals and every class count use unique resolved IDs. Output both `percent_identified` and `percent_assessed`: class count divided by total identified records, and divided by jointly assessed records. Unknown has a count and percentage of identified records; its assessed-frame percentage is null. Include assessed coverage, unknown coverage and marginal identified-frame missingness bounds. These bounds do not include unmapped physical buildings or climate-product errors.

## Outputs and checks

`countries.csv` is the wide national table. `country-hazard-classes.csv` is the country/class long table. `countries.json` provides the same results in JSON. `country-cell-counts.csv` retains the aggregate native-cell support. `validation.json` retains global input-row, duplicate, identity, geographic and class-conservation totals plus output hashes. The source catalog, boundaries, code hashes, fragment receipts and ledger hashes provide the consumed-input provenance. The temporary per-building ledgers are working data; no promise of permanent original-source-byte retention is made.

Required checks include strict threshold equality, source masks, source-cell lookup, unique and overlapping country assignment, invalid geometry, cross-fragment exact duplicates and identity conflicts, country/class count conservation, actual source footer counts, and agreement with the retained Singapore point pilot. Geographic and physical reference validation remain distinct from implementation checks.

## Proposed bounded compute

The official AWS price API reports **USD 1.428/hour** for Linux `c7i.8xlarge` in us-west-2 (32 vCPU, 64 GiB). The proposed one-worker maximum is six hours, or USD 8.568 of instance time, plus approximately USD 0.27 for 400 GiB gp3 capacity over that interval, small I/O/IP/S3 charges and any applicable taxes. An approximate USD 10-12 planning allowance is not an AWS invoice ceiling. The worker will have no inbound network access or account-wide credentials; scoped signed task/output transfers are sufficient. A six-hour OS shutdown timer and terminate-on-shutdown behavior bound the run. Outputs must be transferred before termination. Failed or uncertain launches must be inspected by the saved client token and instance ID before any retry.

The 2-6 hour duration communicated to the user is a planning estimate. Full-fragment benchmarks and observed progress must replace it when available. No global-completion claim may be made until every manifest file and identity bucket is accounted for.

## Measured Free Tier alternative

The original 32-vCPU launch was refused by the account's Free plan. The eligible `m7i-flex.large` alternative has now completed a 5,002,132-record full-fragment benchmark in 39.63 seconds, with all 16 resolved buckets and the consumed-source hash matching a 189.08-second local run. `COMPUTE_ALTERNATIVES.md` records the limits and prior bootstrap failures. The adopted low-memory execution option uses one scan process, 2-GB DuckDB memory, two dedup threads, compact Parquet bucket aggregates and a native final merge. It retains the same scientific counting rules. Full execution is provisionally planned for 8-16 hours with an 18-hour cutoff, using existing Free-plan credits and no plan upgrade.
