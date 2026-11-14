"""Reproduce a bounded Singapore pilot from a pinned Overture GeoParquet file.

This is a purposive engineering pilot, not a probability sample. Points on the
lower AOI edges are included and upper edges excluded. The centroid sensitivity
uses the same point-on-surface-selected ID frame. Unsupported geometry aborts.
"""
import csv
import hashlib
import json
from pathlib import Path

import duckdb
from shapely import from_wkb

BASE = Path(__file__).resolve().parents[1]
BBOX = (103.84, 1.28, 103.86, 1.30)


def main():
    source = BASE / "data/source/overture-pilot-item.json"
    item = json.loads(source.read_text())
    url = item["assets"]["aws"]["href"]
    out = BASE / "data/pilot"
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET extension_directory='{BASE / 'data/duckdb_extensions'}'")
    con.execute("INSTALL httpfs")
    con.execute("LOAD httpfs")
    con.execute("SET enable_geoparquet_conversion=false")
    xmin, ymin, xmax, ymax = BBOX
    rows = con.execute(
        "SELECT id, geometry, to_json(sources) FROM read_parquet(?) "
        "WHERE bbox.xmin <= ? AND bbox.xmax >= ? "
        "AND bbox.ymin <= ? AND bbox.ymax >= ? ORDER BY id",
        [url, xmax, xmin, ymax, ymin],
    ).fetchall()
    seen = {}
    records = []
    duplicate_rows = 0
    for identity, wkb, lineage in rows:
        if not identity:
            raise ValueError("Missing source ID")
        signature = (bytes(wkb), lineage)
        if identity in seen:
            if seen[identity] != signature:
                raise ValueError(f"Conflicting source ID {identity}")
            duplicate_rows += 1
            continue
        seen[identity] = signature
        geom = from_wkb(wkb)
        if geom.geom_type not in ("Polygon", "MultiPolygon") or geom.is_empty or not geom.is_valid:
            raise ValueError(f"Unsupported/invalid geometry for {identity}")
        if geom.bounds[2] - geom.bounds[0] > 180:
            raise ValueError(f"Antimeridian geometry requires separate handling: {identity}")
        primary, centroid = geom.representative_point(), geom.centroid
        if xmin <= primary.x < xmax and ymin <= primary.y < ymax:
            records.append((identity, primary, centroid, lineage, hashlib.sha256(wkb).hexdigest()))
    for label, index in [("point-on-surface", 1), ("centroid", 2)]:
        with (out / f"{label}.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["building_id", "longitude", "latitude", "sources_json", "geometry_sha256"])
            for record in records:
                writer.writerow([record[0], record[index].x, record[index].y, record[3], record[4]])
    receipt = {
        "scope": "Singapore purposive AOI; not a national or global result",
        "release": "2026-10-21.0",
        "bbox": BBOX,
        "selection": "point-on-surface within [xmin,xmax) x [ymin,ymax)",
        "building_type": "building; building_part excluded by source path",
        "source_url": url,
        "stac_item_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_partition_candidates": len(rows),
        "identical_source_rows_removed": duplicate_rows,
        "selected_unique_ids": len(records),
        "remote_full_partition_sha256": None,
        "remote_checksum_limitation": "HTTP range query; complete 525861354-byte partition not downloaded or fingerprinted.",
        "point_engine": "Shapely representative_point; centroid sensitivity on identical selected IDs",
    }
    (out / "extraction-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
