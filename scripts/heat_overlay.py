"""Count a declared building-point frame in World Bank WBGT hazard cells.

Exploratory implementation. Input CSV: building_id,longitude,latitude.
Conflicting IDs fail; identical ID/coordinate repeats count once. Missing
coordinates, zero-valued heat cells and uncovered cells remain unknown.
"""
import argparse
import csv
import hashlib
import json
import math
import sqlite3
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

import rasterio


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def hazard_class(values):
    """Adapt report Table 2 to one cell; thresholds are strictly greater."""
    if any(v is None or not math.isfinite(v) for v in values):
        return "unknown", "missing_sample"
    if any(v == 0 for v in values):
        return "unknown", "zero_value_unverified"
    # Negative finite values are not automatically missing temperatures.
    if values[0] > values[1] + 1e-5 or values[1] > values[2] + 1e-5:
        return "unknown", "nonmonotonic_return_levels"
    if values[0] > 32:
        return "high", "assessed"
    if values[1] > 28:
        return "medium", "assessed"
    if values[2] > 25:
        return "low", "assessed"
    return "very_low", "assessed"


def point_values(rasters, lon, lat):
    if not (math.isfinite(lon) and math.isfinite(lat)
            and -180 <= lon <= 180 and -90 <= lat <= 90):
        return [None] * 3, "invalid_coordinates"
    values = []
    for src in rasters:
        row, col = src.index(lon, lat)
        if not (0 <= row < src.height and 0 <= col < src.width):
            return [None] * 3, "outside_raster"
        sample = next(src.sample([(lon, lat)], masked=True))[0]
        if getattr(sample, "mask", False):
            return [None] * 3, "raster_nodata"
        values.append(float(sample) * src.scales[0] + src.offsets[0])
    return values, None


def run(points, raster_dir, out_dir, scope_label):
    points, raster_dir, out_dir = map(Path, (points, raster_dir, out_dir))
    out_dir.mkdir(parents=True, exist_ok=True)
    # Avoid leaving a previous successful summary beside a failed rerun.
    if (out_dir / "summary.json").exists():
        raise ValueError("Use a fresh output directory for each run")
    raster_paths = [raster_dir / f"GLB_HS_RP{rp}.tif" for rp in (5, 20, 100)]
    classes, reasons = Counter(), Counter()
    thresholds = Counter()
    duplicates = 0
    with ExitStack() as stack:
        rasters = [stack.enter_context(rasterio.open(p)) for p in raster_paths]
        for src in rasters:
            if str(src.crs) != "EPSG:4326" or src.count != 1:
                raise ValueError("Expected one-band EPSG:4326 source rasters")
            if src.transform != rasters[0].transform or src.shape != rasters[0].shape:
                raise ValueError("Source grids differ; explicit alignment review required")
        db = sqlite3.connect(out_dir / "ids.sqlite")
        stack.callback(db.close)
        db.execute("CREATE TABLE seen (id TEXT PRIMARY KEY, lon TEXT, lat TEXT)")
        f = stack.enter_context(points.open(newline=""))
        output = stack.enter_context((out_dir / "samples.csv").open("w", newline=""))
        writer = csv.writer(output)
        writer.writerow(["building_id", "longitude", "latitude", "wbgt_rp5_c",
                         "wbgt_rp20_c", "wbgt_rp100_c", "hazard_class", "status"])
        reader = csv.DictReader(f)
        required = {"building_id", "longitude", "latitude"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing columns: {required}")
        for line, record in enumerate(reader, 2):
            identity = record["building_id"].strip()
            if not identity:
                raise ValueError(f"Missing building ID on input line {line}")
            coords = (record["longitude"].strip(), record["latitude"].strip())
            previous = db.execute("SELECT lon,lat FROM seen WHERE id=?", (identity,)).fetchone()
            if previous is not None:
                if previous != coords:
                    raise ValueError(f"Conflicting coordinates for building ID {identity}")
                duplicates += 1
                continue
            db.execute("INSERT INTO seen VALUES (?,?,?)", (identity, *coords))
            try:
                values, reason = point_values(rasters, *map(float, coords))
            except (ValueError, TypeError):
                values, reason = [None] * 3, "invalid_coordinates"
            cls, check = hazard_class(values)
            reason = reason or check
            classes[cls] += 1
            reasons[reason] += 1
            if cls != "unknown":
                for rp, value in zip((5, 20, 100), values):
                    for cutoff in (25, 28, 32):
                        if value > cutoff:
                            thresholds[f"rp{rp}_gt{cutoff}"] += 1
            writer.writerow([identity, *coords, *values, cls, reason])
    n = sum(classes.values())
    unknown = classes["unknown"]
    assessed = n - unknown
    exposed = classes["medium"] + classes["high"]
    pct = lambda a, b: 100 * a / b if b else None
    summary = {
        "status": "exploratory_source_frame_result",
        "scope": scope_label,
        "input_sha256": sha256(points),
        "raster_sha256": {p.name: sha256(p) for p in raster_paths},
        "identified_buildings": n,
        "assessed_buildings": assessed,
        "unknown_buildings": unknown,
        "identical_id_coordinate_repeats_removed": duplicates,
        "class_counts": {k: classes[k] for k in ("high", "medium", "low", "very_low", "unknown")},
        "status_counts": dict(reasons),
        "medium_or_high_count": exposed,
        "medium_or_high_percent_assessed": pct(exposed, assessed),
        "high_percent_assessed": pct(classes["high"], assessed),
        "coverage_percent_identified": pct(assessed, n),
        "identified_frame_missingness_bounds_percent": [pct(exposed, n), pct(exposed + unknown, n)],
        "strict_threshold_counts_among_jointly_assessed": {
            f"rp{rp}_gt{cutoff}": thresholds[f"rp{rp}_gt{cutoff}"]
            for rp in (5, 20, 100) for cutoff in (25, 28, 32)
        },
        "limitations": [
            "No physical accuracy or inventory completeness validation.",
            "Climate period unresolved: catalog 1980-2009; report 1981-2010.",
            "Zero samples conservatively unknown; source mask semantics unverified.",
            "Point-level source-rule adaptation differs from source ADM2-maximum map.",
            "Missingness bounds cover identified input IDs only; omitted buildings are unbounded.",
            "Records in one climate cell share model support and are not independent climate observations.",
        ],
    }
    assert sum(summary["class_counts"].values()) == n
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", required=True)
    parser.add_argument("--raster-dir", default="data/source")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--scope-label", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.points, args.raster_dir, args.out_dir, args.scope_label), indent=2))
