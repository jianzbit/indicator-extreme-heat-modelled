# Compute alternatives after the 32-vCPU launch refusal

The original AWS rejection applies to `c7i.8xlarge`; upgrading the account is not the only possible path. On 14 November 2026 the authenticated EC2 instance-type query returned `m7i-flex.large` as Free Tier eligible, with **2 vCPU and 8 GiB RAM**. Official AWS documentation lists this type among free-account-plan offerings. Its current Oregon Linux on-demand reference rate is USD 0.09576/hour; free-account usage consumes the available allowance/credits under its plan. Eligibility does not independently prove that a particular launch, quota or remaining credit balance will suffice for the full job.

## Bounded small-worker benchmark

The new `--plan free-tier-benchmark` path runs one complete pinned Overture source fragment using one scan process, a 2-GB DuckDB memory limit and two deduplication threads. It provisions 40 GiB of encrypted temporary storage, no inbound access and no account credentials on the worker. The OS termination timer is **one hour** and the child computation deadline is 45 minutes, leaving time for compact result transfer. This benchmark does not initiate the full 512-fragment run.

All 16 identity buckets of the selected fragment are checked, so the test includes scanning and identity aggregation. It emits a clearly labelled fragment-benchmark receipt, without national output tables. A complete fragment benchmark is still geographically purposive; input complexity, regional distribution, sustained CPU/network limits and larger global deduplication spills can change the full-run cost and time.

Run with `python scripts/launch_global_worker.py --plan free-tier-benchmark --launch`. State, client token and private transfer receipts use their own directory under `data/infrastructure/free-tier-benchmark`. A live or uncertain instance must be inspected before any new attempt. The previously rejected 32-vCPU plan keeps its separate identity and launch record.

The remaining global work may need finer identity buckets and a larger temporary disk to fit 8 GiB efficiently. A long small-machine run could take days; no defensible duration is asserted until measured. Resource and credit limits must be checked before expanding the bounded benchmark.

## Other routes

An existing research server or Coder workspace could run the same pinned method. The installed Coder CLI currently reports an expired/signed-out session, so no remote workspace capacity was verified. The local workstation currently has approximately **24 GiB free disk**, insufficient for the present full global identity ledger and spill design. A local route would require more temporary storage or a separately validated memory/disk-saving design. None of these routes requires changing the selected Overture inventory or sampling only a subset for the final indicator.

Sources: [AWS EC2 Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html), [AWS free and paid account plans](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html), authenticated EC2 `describe-instance-types` response, official AWS Pricing API and local environment checks.
