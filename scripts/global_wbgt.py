"""Global, checkpointed Overture point-on-surface / WBGT country counts.

Each source fragment is read once. A compact 16-bucket identity ledger enables
exact global GERS-ID grouping before country aggregation. Country overlaps and
unlocated geometries stay explicit; no country is selected by arbitrary order.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import time
import uuid

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.fs as pafs
import pyarrow.parquet as pq
import pycountry
import rasterio
import shapely

ROOT = Path(__file__).resolve().parents[1]
CLASSES = ["high", "medium", "low", "very_low", "unknown"]
REASONS = ["assessed", "zero_value_unverified", "raster_nodata", "nonfinite_value",
           "nonmonotonic_return_levels", "invalid_or_unsupported_geometry",
           "outside_raster", "identity_conflict"]
SCHEMA = pa.schema([("id", pa.binary(16)), ("gh", pa.binary(32)),
                    ("country", pa.uint16()), ("cell", pa.int32()),
                    ("class", pa.uint8()), ("reason", pa.uint8())])


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temp.replace(path)


def source_path(url):
    prefix = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
    if not url.startswith(prefix):
        raise ValueError("Unexpected source asset host")
    return "overturemaps-us-west-2/" + url.removeprefix(prefix)


def prepare_boundaries(work):
    dest = work / "boundaries.json"
    manifest = ROOT / "data/source/global/division_area-manifest.json"
    if dest.exists():
        cached = json.loads(dest.read_text())
        if cached["manifest_sha256"] != sha(manifest):
            raise ValueError("Boundary manifest changed")
        return cached
    items = json.loads(manifest.read_text())["files"]
    con = duckdb.connect()
    con.execute("SET extension_directory=?", [str(work / "extensions")])
    con.execute("INSTALL httpfs")
    con.execute("LOAD httpfs")
    con.execute("SET enable_geoparquet_conversion=false")
    con.execute("SET threads=4")
    rows = con.execute("SELECT id,country,geometry FROM read_parquet(?) "
                       "WHERE subtype='country' AND is_territorial=true ORDER BY country,id",
                       [[x["url"] for x in items]]).fetchall()
    countries = {}
    for identity, alpha2, raw in rows:
        if alpha2 is None:
            raise ValueError("Territorial country polygon without country code")
        countries.setdefault(alpha2, []).append((identity, bytes(raw)))
    entries = []
    for alpha2, parts in sorted(countries.items()):
        geometry = shapely.union_all(shapely.from_wkb([p[1] for p in parts]))
        if not geometry.is_valid or geometry.is_empty:
            raise ValueError(f"Invalid country geometry: {alpha2}")
        country = pycountry.countries.get(alpha_2=alpha2)
        entries.append({"alpha2": alpha2, "iso3": country.alpha_3 if country else alpha2,
                        "name": country.name if country else alpha2,
                        "ids": [p[0] for p in parts], "wkb_hex": geometry.wkb_hex})
    result = {"manifest_sha256": sha(manifest), "source_rows": len(rows),
              "filter": "subtype=country AND is_territorial=true", "countries": entries,
              "assignment": "unique country covering original point-on-surface; multiple countries ambiguous"}
    save(dest, result)
    con.close()
    return result


def heat_lookup(source_dir):
    arrays, masks, metadata = [], [], None
    for rp in (5, 20, 100):
        with rasterio.open(Path(source_dir) / f"GLB_HS_RP{rp}.tif") as src:
            meta = (str(src.crs), src.shape, tuple(src.transform))
            if meta[0] != "EPSG:4326" or src.count != 1 or (metadata and meta != metadata):
                raise ValueError("Heat sources require identical one-band EPSG:4326 grids")
            metadata = meta
            masked = src.read(1, masked=True)
            arrays.append(masked.data.astype(np.float64) * src.scales[0] + src.offsets[0])
            masks.append(np.ma.getmaskarray(masked))
    a, b, c = arrays
    cls = np.where(a > 32, 0, np.where(b > 28, 1, np.where(c > 25, 2, 3))).astype(np.uint8)
    reason = np.zeros(a.shape, dtype=np.uint8)
    reason[(a > b + 1e-5) | (b > c + 1e-5)] = 4
    reason[~(np.isfinite(a) & np.isfinite(b) & np.isfinite(c))] = 3
    reason[np.logical_or.reduce(masks)] = 2
    reason[(a == 0) | (b == 0) | (c == 0)] = 1
    cls[reason != 0] = 4
    return cls, reason, metadata


def init_worker(boundaries, source_dir):
    global TREE, COMPONENTS, OWNERS, NCOUNTRIES, HEAT, HREASON, TRANSFORM, WIDTH, HEIGHT, FS
    pa.set_cpu_count(1)
    pa.set_io_thread_count(2)
    countries = shapely.from_wkb([bytes.fromhex(c["wkb_hex"]) for c in boundaries["countries"]])
    COMPONENTS, OWNERS = shapely.get_parts(countries, return_index=True)
    shapely.prepare(COMPONENTS)
    TREE = shapely.STRtree(COMPONENTS)
    NCOUNTRIES = len(countries)
    HEAT, HREASON, metadata = heat_lookup(source_dir)
    HEIGHT, WIDTH = metadata[1]
    TRANSFORM = metadata[2]
    FS = pafs.S3FileSystem(anonymous=True, region="us-west-2", connect_timeout=30, request_timeout=120)


def assign_countries(points):
    # Extra rows: unmatched point, multiple sovereign-country matches, unlocated geometry.
    countries = np.full(len(points), NCOUNTRIES, dtype=np.uint16)
    point_i, part_i = TREE.query(points)
    covered = shapely.covers(COMPONENTS[part_i], points[point_i])
    point_i, part_i = point_i[covered], part_i[covered]
    pairs = np.unique(point_i.astype(np.int64) * NCOUNTRIES + OWNERS[part_i])
    if len(pairs):
        pi, ci = np.divmod(pairs, NCOUNTRIES)
        unique_pi, counts = np.unique(pi, return_counts=True)
        countries[pi] = ci
        countries[unique_pi[counts > 1]] = NCOUNTRIES + 1
    return countries


def classify_batch(batch):
    raw = batch.column(batch.schema.get_field_index("geometry")).to_pylist()
    geometries = shapely.from_wkb(raw, on_invalid="ignore")
    bounds = shapely.bounds(geometries)
    valid = (shapely.is_valid(geometries) & ~shapely.is_empty(geometries)
             & np.isin(shapely.get_type_id(geometries), [3, 6])
             & np.isfinite(bounds).all(axis=1) & ((bounds[:, 2] - bounds[:, 0]) <= 180))
    n = len(raw)
    countries = np.full(n, NCOUNTRIES + 2, dtype=np.uint16)
    cells = np.full(n, -1, dtype=np.int32)
    classes = np.full(n, 4, dtype=np.uint8)
    reasons = np.full(n, 5, dtype=np.uint8)
    keep = np.flatnonzero(valid)
    if len(keep):
        points = shapely.point_on_surface(geometries[keep])
        x, y = shapely.get_x(points), shapely.get_y(points)
        countries[keep] = assign_countries(points)
        a, b, c, d, e, f = TRANSFORM[:6]
        if b != 0 or d != 0:
            raise ValueError("Rotated grid requires explicit implementation")
        col = np.floor((x - c) / a).astype(np.int64)
        row = np.floor((y - f) / e).astype(np.int64)
        inside = ((x >= -180) & (x <= 180) & (y >= -90) & (y <= 90)
                  & (col >= 0) & (col < WIDTH) & (row >= 0) & (row < HEIGHT))
        reasons[keep] = 6
        take = keep[inside]
        cells[take] = row[inside] * WIDTH + col[inside]
        classes[take] = HEAT[row[inside], col[inside]]
        reasons[take] = HREASON[row[inside], col[inside]]
    text_ids = batch.column(batch.schema.get_field_index("id")).to_pylist()
    if any(not isinstance(i, str) or not i.strip() for i in text_ids):
        raise ValueError("Missing/non-string GERS ID: source-frame accounting unresolved")
    identities = [uuid.UUID(i).bytes for i in text_ids]
    fingerprints = [hashlib.sha256(w if w is not None else b"NULL_GEOMETRY").digest() for w in raw]
    return pa.Table.from_arrays([pa.array(identities, type=pa.binary(16)),
                                pa.array(fingerprints, type=pa.binary(32)),
                                pa.array(countries), pa.array(cells), pa.array(classes),
                                pa.array(reasons)], schema=SCHEMA)


def scan_fragment(job):
    work_string, item, run_signature = job
    work = Path(work_string)
    dest = work / "shards" / item["id"]
    if dest.exists():
        receipt = json.loads((dest / "receipt.json").read_text())
        if receipt["run_signature"] != run_signature or receipt["source"] != item:
            raise ValueError("Stale/incompatible fragment checkpoint")
        for f, h in receipt["ledger_sha256"].items():
            if sha(dest / f) != h:
                raise ValueError("Ledger checksum mismatch")
        return receipt
    temp = dest.with_suffix(".part")
    last = None
    for attempt in range(3):
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(parents=True)
        writers = {}
        count = 0
        start = time.time()
        digest = hashlib.sha256()
        reason_counts = np.zeros(len(REASONS), dtype=np.int64)
        try:
            source = pq.ParquetFile(source_path(item["url"]), filesystem=FS, pre_buffer=True)
            if source.metadata.num_rows != item["rows"]:
                raise ValueError("STAC and Parquet footer row counts differ")
            for batch in source.iter_batches(batch_size=65536, columns=["id", "geometry"], use_threads=False):
                digest.update(batch.serialize())
                ledger = classify_batch(batch)
                identity = ledger["id"].to_pylist()
                bucket = np.fromiter((i[0] >> 4 for i in identity), dtype=np.uint8, count=len(identity))
                reason_counts += np.bincount(ledger["reason"].to_numpy(), minlength=len(REASONS))
                for b in np.unique(bucket):
                    label = f"bucket-{int(b):02}.parquet"
                    if label not in writers:
                        writers[label] = pq.ParquetWriter(temp / label, SCHEMA, compression="zstd")
                    writers[label].write_table(ledger.filter(pa.array(bucket == b)))
                count += batch.num_rows
            if count != item["rows"]:
                raise ValueError("Fragment row conservation failed")
        except Exception as exc:
            last = exc
        else:
            last = None
        finally:
            for writer in writers.values():
                writer.close()
        if last is None:
            break
        if attempt == 2:
            raise RuntimeError(f"Fragment {item['id']} failed") from last
        time.sleep(5 * (attempt + 1))
    receipt = {"source": item, "run_signature": run_signature, "source_rows": count,
               "projected_id_geometry_arrow_batches_sha256": digest.hexdigest(),
               "reason_counts_before_identity_resolution": dict(zip(REASONS, map(int, reason_counts))),
               "elapsed_seconds": time.time() - start,
               "ledger_sha256": {p.name: sha(p) for p in sorted(temp.glob("*.parquet"))}}
    save(temp / "receipt.json", receipt)
    temp.replace(dest)
    return receipt


def aggregate_bucket(work, bucket, ambiguous_country, signature, compact=False):
    dest = work / "aggregation" / f"bucket-{bucket:02}.json"
    if dest.exists():
        result = json.loads(dest.read_text())
        if result["run_signature"] != signature:
            raise ValueError("Stale aggregate checkpoint")
        return result
    files = [str(p) for p in sorted((work / "shards").glob(f"*/bucket-{bucket:02}.parquet"))]
    if not files:
        result = {"bucket": bucket, "run_signature": signature, "rows": [], "unique_ids": 0,
                  "raw_rows": 0, "conflicting_ids": 0}
        save(dest, result)
        return result
    scratch = work / "spill"
    scratch.mkdir(exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit=?", [os.environ.get("WBGT_DEDUP_MEMORY", "32GB")])
    con.execute("SET temp_directory=?", [str(scratch)])
    con.execute("SET max_temp_directory_size='200GB'")
    con.execute("SET threads=?", [int(os.environ.get("WBGT_DEDUP_THREADS", "16"))])
    con.execute("SET preserve_insertion_order=false")
    query = """WITH grouped AS (
        SELECT id,min(country) lo_country,max(country) hi_country,
          min(cell) lo_cell,max(cell) hi_cell,min(class) lo_class,max(class) hi_class,
          min(reason) lo_reason,max(reason) hi_reason,min(gh) lo_hash,max(gh) hi_hash,
          count(*) copies
        FROM read_parquet(?) GROUP BY id
      ), resolved AS (
        SELECT CASE WHEN lo_country<>hi_country THEN ? ELSE lo_country END country,
          CASE WHEN lo_hash<>hi_hash OR lo_cell<>hi_cell OR lo_class<>hi_class
            OR lo_reason<>hi_reason OR lo_country<>hi_country THEN -1 ELSE lo_cell END cell,
          CASE WHEN lo_hash<>hi_hash OR lo_cell<>hi_cell OR lo_class<>hi_class
            OR lo_reason<>hi_reason OR lo_country<>hi_country THEN 4 ELSE lo_class END class,
          CASE WHEN lo_hash<>hi_hash OR lo_cell<>hi_cell OR lo_class<>hi_class
            OR lo_reason<>hi_reason OR lo_country<>hi_country THEN 7 ELSE lo_reason END reason,
          copies
        FROM grouped
      ) SELECT country,cell,class,reason,count(*) buildings,sum(copies) source_rows
        FROM resolved GROUP BY country,cell,class,reason ORDER BY country,cell,class,reason"""
    if compact:
        target = work / "aggregation" / f"bucket-{bucket:02}.parquet"
        target.parent.mkdir(exist_ok=True)
        reader = con.sql(query, params=[files, ambiguous_country]).to_arrow_reader(65536)
        unique_ids = raw_rows = conflicts = 0
        with pq.ParquetWriter(target, reader.schema, compression="zstd") as writer:
            for batch in reader:
                writer.write_batch(batch)
                n = batch.column(batch.schema.get_field_index("buildings")).to_numpy(zero_copy_only=False)
                raw = batch.column(batch.schema.get_field_index("source_rows")).to_numpy(zero_copy_only=False)
                reason = batch.column(batch.schema.get_field_index("reason")).to_numpy(zero_copy_only=False)
                unique_ids += int(n.sum())
                raw_rows += int(raw.sum())
                conflicts += int(n[reason == 7].sum())
        con.close()
        result = {"bucket": bucket, "run_signature": signature, "unique_ids": unique_ids,
                  "raw_rows": raw_rows, "conflicting_ids": conflicts,
                  "result_table": target.name, "result_sha256": sha(target)}
        save(dest, result)
        return result
    rows = con.execute(query, [files, ambiguous_country]).fetchall()
    con.close()
    result = {"bucket": bucket, "run_signature": signature, "rows": rows,
              "unique_ids": sum(r[4] for r in rows), "raw_rows": sum(r[5] for r in rows),
              "conflicting_ids": sum(r[4] for r in rows if r[3] == 7)}
    save(dest, result)
    return result


def publish_tables(work, boundaries, aggregates, source_rows, signature,
                   precomputed_class_counts=None, cell_table_already_written=False):
    entries = boundaries["countries"] + [
        {"iso3": "__UNASSIGNED__", "name": "No country boundary covers point"},
        {"iso3": "__AMBIGUOUS__", "name": "Multiple country assignments"},
        {"iso3": "__UNLOCATED__", "name": "Invalid/unsupported source geometry"}]
    class_counts = np.zeros((len(entries), 5), dtype=np.int64)
    reason_counts = np.zeros((len(entries), len(REASONS)), dtype=np.int64)
    counts = {}
    if precomputed_class_counts is not None:
        class_counts = np.asarray(precomputed_class_counts, dtype=np.int64)
        if class_counts.shape != (len(entries), 5):
            raise ValueError("Wrong country/class aggregate dimensions")
    else:
        for a in aggregates:
            for country, cell, cls, reason, buildings, raw in a["rows"]:
                class_counts[country, cls] += buildings
                reason_counts[country, reason] += buildings
                key = (country, cell, cls, reason)
                counts[key] = counts.get(key, 0) + buildings
    out = work / "outputs"
    out.mkdir(exist_ok=True)
    if not cell_table_already_written:
        with (out / "country-cell-counts.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["iso3", "source_cell", "hazard_class", "sample_status", "buildings"])
            for (country, cell, cls, reason), n in sorted(counts.items()):
                writer.writerow([entries[country]["iso3"], cell, CLASSES[cls], REASONS[reason], n])
    with (ROOT / "config/countries.csv").open(encoding="utf-8-sig") as roster_file:
        roster = list(csv.DictReader(roster_file))
    main_codes = {r["iso3"] for r in roster}
    indexed = {e["iso3"]: i for i, e in enumerate(entries)}
    full_entries = [(r["iso3"], r["country_name"], "national") for r in roster]
    full_entries += [(e["iso3"], e["name"], "supplementary") for e in entries if e["iso3"] not in main_codes]
    rows, long_rows = [], []
    for code, name, group in full_entries:
        if code not in indexed:
            rows.append({"iso3": code, "country_name": name, "reporting_group": group,
                         "status": "boundary_missing", "identified_buildings": None})
            for cls in CLASSES:
                long_rows.append({"iso3": code, "country_name": name, "reporting_group": group,
                                  "status": "boundary_missing", "hazard_class": cls})
            continue
        idx = indexed[code]
        total = int(class_counts[idx].sum())
        unknown = int(class_counts[idx, 4])
        assessed = total - unknown
        pct = lambda a, b: 100 * a / b if b else None
        context = {"iso3": code, "country_name": name, "reporting_group": group,
                   "status": "processed_mapped_frame", "identified_buildings": total,
                   "assessed_buildings": assessed, "unknown_buildings": unknown,
                   "coverage_percent_identified": pct(assessed, total),
                   "unknown_percent_identified": pct(unknown, total)}
        row = dict(context)
        for j, cls in enumerate(CLASSES):
            n = int(class_counts[idx, j])
            row[cls + "_count"] = n
            row[cls + "_percent_identified"] = pct(n, total)
            row[cls + "_percent_assessed"] = pct(n, assessed) if cls != "unknown" else None
            long_rows.append(dict(context, hazard_class=cls, building_count=n,
                                  percent_identified=pct(n, total),
                                  percent_assessed=pct(n, assessed) if cls != "unknown" else None,
                                  lower_identified_frame_percent=pct(n, total) if cls != "unknown" else None,
                                  upper_identified_frame_percent=pct(n + unknown, total) if cls != "unknown" else None))
        rows.append(row)
    def csv_write(path, records):
        fields = list(dict.fromkeys(k for row in records for k in row))
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fields)
            writer.writeheader()
            writer.writerows(records)
    csv_write(out / "countries.csv", rows)
    csv_write(out / "country-hazard-classes.csv", long_rows)
    save(out / "countries.json", {"method_signature": signature, "countries": rows})
    unique = sum(a["unique_ids"] for a in aggregates)
    raw = sum(a["raw_rows"] for a in aggregates)
    assert raw == source_rows
    assert int(class_counts.sum()) == unique
    receipt = {"status": "completed_global_mapped_frame", "run_signature": signature,
               "release": "2026-10-21.0", "source_rows": source_rows, "unique_gers_ids": unique,
               "duplicate_rows_removed": raw - unique,
               "identity_conflicts": sum(a["conflicting_ids"] for a in aggregates),
               "global_class_counts_including_unassigned": dict(zip(CLASSES, map(int, class_counts.sum(axis=0)))),
               "geographic_diagnostics": {entries[i]["iso3"]: int(class_counts[i].sum()) for i in range(len(entries)-3, len(entries))},
               "country_boundary_count": len(boundaries["countries"]), "national_roster_count": len(roster),
               "missing_roster_boundaries": [r["iso3"] for r in rows if r["status"] == "boundary_missing"],
               "checks": {"source_row_conservation": True, "unique_id_conservation": True,
                          "country_assignment_mutually_exclusive": True},
               "limitations": ["Mapped building records, not a complete physical-stock census.",
                               "Historical climate baseline unresolved: catalog 1980-2009 versus report 1981-2010.",
                               "Exact-zero heat samples conservatively unknown; publisher mask semantics unverified.",
                               "Source-rule point classification differs from ADM2-maximum map.",
                               "Country boundaries and overlaps follow pinned Overture; sovereignty is not adjudicated.",
                               "Engineering consistency is separate from independent physical validation."]}
    receipt["output_sha256"] = {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()}
    save(out / "validation.json", receipt)
    return receipt


def publish_compact_tables(work, boundaries, aggregates, source_rows, signature):
    """Merge bucket tables natively, retaining only 5 x country counts in Python."""
    files = [str(work / "aggregation" / a["result_table"]) for a in aggregates if a.get("result_table")]
    for a in aggregates:
        if a.get("result_table") and sha(work / "aggregation" / a["result_table"]) != a["result_sha256"]:
            raise ValueError("Compact aggregate checksum mismatch")
    if not files:
        raise ValueError("No compact identity aggregates")
    entries = [c["iso3"] for c in boundaries["countries"]] + ["__UNASSIGNED__", "__AMBIGUOUS__", "__UNLOCATED__"]
    con = duckdb.connect()
    con.execute("SET memory_limit=?", [os.environ.get("WBGT_DEDUP_MEMORY", "32GB")])
    con.execute("SET threads=?", [int(os.environ.get("WBGT_DEDUP_THREADS", "16"))])
    con.execute("SET temp_directory=?", [str(work / "spill")])
    con.from_parquet(files).create_view("bucket_counts")
    con.execute("CREATE TEMP VIEW merged AS SELECT country,cell,class,reason,sum(buildings)::BIGINT buildings "
                "FROM bucket_counts GROUP BY country,cell,class,reason")
    class_counts = np.zeros((len(entries), 5), dtype=np.int64)
    for country, cls, count in con.execute("SELECT country,class,sum(buildings) FROM bucket_counts GROUP BY country,class").fetchall():
        class_counts[country, cls] = count
    con.register("country_names", pa.table({"country":range(len(entries)), "iso3":entries}))
    con.register("class_names", pa.table({"class":range(len(CLASSES)), "hazard_class":CLASSES}))
    con.register("reason_names", pa.table({"reason":range(len(REASONS)), "sample_status":REASONS}))
    out = work / "outputs"
    out.mkdir(exist_ok=True)
    target = str(out / "country-cell-counts.csv").replace("'", "''")
    con.execute("COPY (SELECT c.iso3,m.cell source_cell,h.hazard_class,r.sample_status,m.buildings "
                "FROM merged m JOIN country_names c USING(country) JOIN class_names h USING(class) "
                "JOIN reason_names r USING(reason) ORDER BY country,cell,class,reason) TO '" + target + "' (HEADER)")
    con.close()
    return publish_tables(work, boundaries, aggregates, source_rows, signature,
                          precomputed_class_counts=class_counts, cell_table_already_written=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--workers", type=int, default=20)
    parser.add_argument("--fragment-limit", type=int)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    boundaries = prepare_boundaries(work)
    manifest_path = ROOT / "data/source/global/building-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    source_dir = ROOT / "data/source"
    pins = {"code_sha256": sha(__file__), "manifest_sha256": sha(manifest_path),
            "boundaries_sha256": sha(work / "boundaries.json"),
            "heat_sha256": {str(rp): sha(source_dir / f"GLB_HS_RP{rp}.tif") for rp in (5,20,100)},
            "point": "original unclipped polygon point_on_surface; wide antimeridian geometry unknown",
            "identity": "global UUID bytes, exact duplicates once, conflicting identity unknown",
            "fragment_limit": args.fragment_limit}
    signature = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
    if (work / "pins.json").exists() and json.loads((work / "pins.json").read_text()) != pins:
        raise ValueError("This work directory belongs to a different run signature")
    save(work / "pins.json", pins)
    files = manifest["files"][:args.fragment_limit] if args.fragment_limit else manifest["files"]
    receipts = []
    start = time.time()
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=context, initializer=init_worker,
                             initargs=(boundaries, str(source_dir))) as pool:
        futures = [pool.submit(scan_fragment, (str(work), item, signature)) for item in files]
        for future in as_completed(futures):
            receipt = future.result()
            receipts.append(receipt)
            progress = {"phase": "scan", "completed_fragments": len(receipts), "total_fragments": len(files),
                        "processed_source_rows": sum(r["source_rows"] for r in receipts),
                        "elapsed_seconds": time.time()-start}
            save(work / "progress.json", progress)
            print(json.dumps(progress), flush=True)
    save(work / "fragment-receipts.json", sorted(receipts, key=lambda r:r["source"]["id"]))
    aggregates = []
    for bucket in range(16):
        aggregates.append(aggregate_bucket(work, bucket, len(boundaries["countries"])+1, signature, compact=True))
        progress = {"phase": "identity_aggregation", "completed_buckets": bucket+1, "total_buckets": 16,
                    "elapsed_seconds": time.time()-start}
        save(work / "progress.json", progress)
        print(json.dumps(progress), flush=True)
    if args.fragment_limit:
        source_rows = sum(f["rows"] for f in files)
        unique_ids = sum(a["unique_ids"] for a in aggregates)
        assert sum(a["raw_rows"] for a in aggregates) == source_rows
        result = {"status": "partial_fragment_benchmark_only", "run_signature": signature,
                  "source_rows": source_rows, "unique_ids": unique_ids,
                  "fragments_processed": len(files), "global_manifest_fragments": len(manifest["files"]),
                  "duplicate_rows_removed": source_rows-unique_ids,
                  "conflicting_ids": sum(a["conflicting_ids"] for a in aggregates),
                  "elapsed_seconds": time.time()-start,
                  "national_results_available": False,
                  "limitation": "Purposive fragment benchmark only; no country coverage or global exposure estimate."}
        save(work / "outputs/validation.json", result)
    else:
        result = publish_compact_tables(work, boundaries, aggregates, sum(f["rows"] for f in files), signature)
    save(work / "progress.json", {"phase": "completed", "scope": result["status"],
                                  "elapsed_seconds": time.time()-start})
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
