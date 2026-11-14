# Compute alternatives after the 32-vCPU launch refusal

The original AWS rejection applies to `c7i.8xlarge`; upgrading the account is not the only possible path. On 14 November 2026 the authenticated EC2 instance-type query returned `m7i-flex.large` as Free Tier eligible, with **2 vCPU and 8 GiB RAM**. Official AWS documentation lists this type among free-account-plan offerings. Its current Oregon Linux on-demand reference rate is USD 0.09576/hour; free-account usage consumes the available allowance/credits under its plan. Eligibility does not independently prove that a particular launch, quota or remaining credit balance will suffice for the full job.

## Bounded small-worker benchmark

The new `--plan free-tier-benchmark` path runs one complete pinned Overture source fragment using one scan process, a 2-GB DuckDB memory limit and two deduplication threads. It provisions 40 GiB of encrypted temporary storage, no inbound access and no account credentials on the worker. The OS termination timer is **one hour** and the child computation deadline is 45 minutes, leaving time for compact result transfer. This benchmark does not initiate the full 512-fragment run.

All 16 identity buckets of the selected fragment are checked, so the test includes scanning and identity aggregation. It emits a clearly labelled fragment-benchmark receipt, without national output tables. A complete fragment benchmark is still geographically purposive; input complexity, regional distribution, sustained CPU/network limits and larger global deduplication spills can change the full-run cost and time.

Run with `python scripts/launch_global_worker.py --plan free-tier-benchmark --launch`. State, client token and private transfer receipts use their own directory under `data/infrastructure/free-tier-benchmark`. A live or uncertain instance must be inspected before any new attempt. The previously rejected 32-vCPU plan keeps its separate identity and launch record.

The remaining global work may need finer identity buckets and a larger temporary disk to fit 8 GiB efficiently. A long small-machine run could take days; no defensible duration is asserted until measured. Resource and credit limits must be checked before expanding the bounded benchmark.

## Measured feasibility and low-memory full run

The corrected small-worker test completed source fragment `00000`: **5,002,132 rows and 5,002,132 unique IDs**. Computation took **39.63 seconds** on the cloud worker and **189.08 seconds** locally. The consumed source-batch SHA-256 and every one of the 16 resolved identity-bucket tables agree between the two systems. The selected fragment contained no repeated IDs or conflicts. All test instances have terminated. Earlier bootstrap configuration failures are retained as execution limitations; they were corrected before this successful result.

One-fragment linear extrapolation gives approximately **5.06 hours for scanning** the complete source-row count. This is not a full-runtime prediction: the fragment is geographically purposive, and sustained performance, complex geometries and full-scale global ID spill/merge remain unmeasured. A provisional **8-16 hour** planning range allows for global aggregation and slower fragments, with an **18-hour** maximum worker duration.

The full low-memory path streams bucket results into Parquet, merges them through DuckDB and retains only the small country/class count matrix in Python. It avoids holding all 16 global cell tables in Python memory. A new equivalence test compares every output table against the reference implementation, and a complete-fragment check verifies all 16 streamed tables. The full source inventory, identity rules, point method, classifications and country denominators are unchanged.

`--plan free-tier-global` uses the eligible 2-vCPU/8-GiB instance, one scan process, 2-GB native dedup memory, two dedup threads and 400-GiB temporary encrypted storage. The reference maximum instance-time allowance is **USD 1.72368** for 18 hours, with storage/IP/request usage also consuming plan credits. It keeps the existing Free account plan; no plan-upgrade API is called. Both guest shutdown and an independent receipt-scoped local guard enforce the duration. The global output still requires complete catalog and identity conservation checks before any national-result claim.

## Other routes

An existing research server or Coder workspace could run the same pinned method. The installed Coder CLI currently reports an expired/signed-out session, so no remote workspace capacity was verified. The local workstation currently has approximately **24 GiB free disk**, insufficient for the present full global identity ledger and spill design. A local route would require more temporary storage or a separately validated memory/disk-saving design. None of these routes requires changing the selected Overture inventory or sampling only a subset for the final indicator.

Sources: [AWS EC2 Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html), [AWS free and paid account plans](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html), authenticated EC2 `describe-instance-types` response, official AWS Pricing API and local environment checks.
