"""Recover the complete pinned Singapore mapped frame for a point/cell map."""
import csv
import gzip
import hashlib
import json
import time
import urllib.request
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

import global_wbgt as global_run

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "data/singapore-map"
OUT = ROOT / "results/singapore-map"


def main():
    WORK.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    boundaries = json.loads((ROOT / "results/global/boundaries.json").read_text())
    sgp = next(c for c in boundaries["countries"] if c["iso3"] == "SGP")
    geom = shapely.from_wkb(bytes.fromhex(sgp["wkb_hex"]))
    xmin, ymin, xmax, ymax = geom.bounds
    manifest = json.loads((ROOT / "data/source/global/building-manifest.json").read_text())
    files = [f for f in manifest["files"] if f["bbox"][0] <= xmax and f["bbox"][2] >= xmin and f["bbox"][1] <= ymax and f["bbox"][3] >= ymin]
    cache = WORK / "building-candidates.parquet"
    start = time.time()
    if not cache.exists():
        con = duckdb.connect()
        con.execute("SET extension_directory=?", [str(ROOT / "data/duckdb_extensions")])
        con.execute("LOAD httpfs")
        con.execute("SET enable_geoparquet_conversion=false")
        con.execute("SET threads=4")
        con.execute("SET memory_limit='2GB'")
        result = con.execute("SELECT id,geometry FROM read_parquet(?) WHERE bbox.xmin <= ? AND bbox.xmax >= ? AND bbox.ymin <= ? AND bbox.ymax >= ?", [[f["url"] for f in files], xmax, xmin, ymax, ymin]).to_arrow_table()
        pq.write_table(result, cache, compression="zstd")
        con.close()
    candidates = pq.read_table(cache)
    raw = candidates["geometry"].to_pylist()
    gs = shapely.from_wkb(raw)
    valid = shapely.is_valid(gs) & ~shapely.is_empty(gs) & np.isin(shapely.get_type_id(gs), [3, 6])
    assert valid.all()
    points = shapely.point_on_surface(gs)
    prelim = np.flatnonzero(shapely.covers(geom, points))
    global_run.init_worker(boundaries, ROOT / "data/source")
    assigned = global_run.assign_countries(points[prelim])
    sgp_index = next(i for i,c in enumerate(boundaries["countries"]) if c["iso3"] == "SGP")
    keep = prelim[assigned == sgp_index]
    ids = np.array(candidates["id"].to_pylist(), dtype=object)[keep]
    assert len(set(ids)) == len(ids), "Unexpected duplicate source IDs"
    x, y = shapely.get_x(points[keep]), shapely.get_y(points[keep])
    a,b,c,d,e,f = global_run.TRANSFORM[:6]
    col, row = np.floor((x-c)/a).astype(int), np.floor((y-f)/e).astype(int)
    cell = row * global_run.WIDTH + col
    cls, reason = global_run.HEAT[row,col], global_run.HREASON[row,col]
    expected_rows = list(csv.DictReader((ROOT / "results/global/outputs/countries.csv").open()))
    expected = next(r for r in expected_rows if r["iso3"] == "SGP")
    counts = {label:int(np.count_nonzero(cls == i)) for i,label in enumerate(global_run.CLASSES)}
    assert len(keep) == int(expected["identified_buildings"])
    assert all(counts[k] == int(expected[k + "_count"]) for k in global_run.CLASSES)
    observed_cells = {int(v):int(n) for v,n in zip(*np.unique(cell, return_counts=True))}
    expected_cells = {}
    with gzip.open(ROOT / "results/global/outputs/country-cell-counts.csv.gz", "rt") as src:
        reader = csv.DictReader(src)
        for r in reader:
            if r.get("iso3") == "SGP":
                key = int(r["source_cell"])
                expected_cells[key] = expected_cells.get(key, 0) + int(r["buildings"])
    # The complete native cell table is an independent reconciliation target.
    if expected_cells:
        assert observed_cells == expected_cells
    else:
        raise ValueError("No Singapore cells found in global export")
    # A spatial order reduces the embedded coordinate payload. All source IDs and
    # full precision coordinates remain in this authoritative point export.
    qx, qy = np.rint(x*1e6).astype(np.int32), np.rint(y*1e6).astype(np.int32)
    xx, yy = (qx-qx.min()).astype(np.uint64), (qy-qy.min()).astype(np.uint64)
    morton=np.zeros(len(x), dtype=np.uint64)
    for bit in range(21):
        morton |= ((xx >> bit) & 1) << (2*bit)
        morton |= ((yy >> bit) & 1) << (2*bit+1)
    order = np.argsort(morton, kind="stable")
    table = pa.table({"point_number":pa.array(np.arange(1,len(x)+1,dtype=np.int32)),
                      "building_id":pa.array(ids[order]), "longitude":pa.array(x[order]),
                      "latitude":pa.array(y[order]), "cell":pa.array(cell[order]),
                      "hazard_class":pa.array([global_run.CLASSES[i] for i in cls[order]]),
                      "unknown_reason":pa.array([global_run.REASONS[i] for i in reason[order]])})
    point_file=OUT / "building-points.parquet"
    pq.write_table(table, point_file, compression="zstd")
    with gzip.GzipFile(filename=str(OUT / "building-points.csv.gz"), mode="wb", mtime=0) as gz:
        import io
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as stream:
            writer=csv.writer(stream)
            writer.writerow(table.column_names)
            writer.writerows(zip(*(table[k].to_pylist() for k in table.column_names)))
    receipt={"status":"passed", "release":manifest["release"], "scope":"All uniquely assigned Singapore building records, original point-on-surface geometry; no sampling",
             "source_fragments":files, "source_manifest_sha256":global_run.sha(ROOT / "data/source/global/building-manifest.json"),
             "source_rows_in_bounding_box":len(candidates), "boundary_manifest_sha256":boundaries["manifest_sha256"],
             "selected_unique_buildings":len(table), "class_counts":counts,
             "exact_global_country_class_match":True, "exact_global_country_cell_match":observed_cells == expected_cells,
             "native_cell_count":len(observed_cells), "cell_counts":observed_cells,
             "point_export_sha256":global_run.sha(point_file), "csv_gzip_sha256":global_run.sha(OUT / "building-points.csv.gz"),
             "extraction_seconds":time.time()-start,
             "display_precision_note":"The display builder records its chosen coordinate quantization in display-audit.json. Classification uses original full-precision coordinates and native cells; these point exports retain original coordinates and GERS IDs."}
    (OUT / "extraction-audit.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2),flush=True)
    planning=WORK / "planning-areas.geojson"
    if not planning.exists():
        endpoint="https://api-open.data.gov.sg/v1/public/api/datasets/d_2cc750190544007400b2cfd5d7f53209/poll-download"
        with urllib.request.urlopen(endpoint,timeout=30) as response:
            download=json.load(response)
        assert download["code"] == 0
        with urllib.request.urlopen(download["data"]["url"],timeout=60) as response:
            planning.write_bytes(response.read())
    print("Planning areas downloaded", planning.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
