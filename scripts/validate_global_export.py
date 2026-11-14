"""Audit a completed global export against source pins and original heat rasters.

Checks exported cell/class accounting independently of the global aggregation
implementation. It does not validate physical temperature or stock completeness.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[1]
CLASSES = ["high", "medium", "low", "very_low", "unknown"]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def audit(work):
    work = Path(work)
    out = work / "outputs"
    validation = json.loads((out / "validation.json").read_text())
    if validation["status"] != "completed_global_mapped_frame":
        raise ValueError("Export does not claim complete source-frame execution")
    source = json.loads((ROOT / "data/source/global/building-manifest.json").read_text())
    assert validation["source_rows"] == source["rows"] == 2533842612
    pins = json.loads((work/"pins.json").read_text())
    assert pins["fragment_limit"] is None
    assert pins["manifest_sha256"] == sha(ROOT/"data/source/global/building-manifest.json")
    assert pins["boundaries_sha256"] == sha(work/"boundaries.json")
    for rp in (5,20,100):
        assert pins["heat_sha256"][str(rp)] == sha(ROOT/f"data/source/GLB_HS_RP{rp}.tif")
    for name,digest in validation["output_sha256"].items():
        assert Path(name).name == name
        assert sha(out/name) == digest, name
    fragments = json.loads((work/"fragment-receipts.json").read_text())
    expected = {f["id"]:f for f in source["files"]}
    assert len(fragments) == len(expected) == 512
    assert len({r["source"]["id"] for r in fragments}) == 512
    for r in fragments:
        assert r["source"] == expected[r["source"]["id"]]
        assert r["source_rows"] == r["source"]["rows"]
        assert r["run_signature"] == validation["run_signature"]
        assert re.fullmatch(r"[0-9a-f]{64}",r["projected_id_geometry_arrow_batches_sha256"])
    buckets=[]
    for i in range(16):
        r=json.loads((work/f"aggregation/bucket-{i:02}.json").read_text())
        assert r["bucket"]==i and r["run_signature"]==validation["run_signature"]
        if r.get("result_table"):
            assert Path(r["result_table"]).name==r["result_table"]
            assert sha(work/"aggregation"/r["result_table"])==r["result_sha256"]
        buckets.append(r)
    assert sum(r["raw_rows"] for r in buckets)==validation["source_rows"]
    assert sum(r["unique_ids"] for r in buckets)==validation["unique_gers_ids"]
    assert sum(r["conflicting_ids"] for r in buckets)==validation["identity_conflicts"]
    assert validation["source_rows"]-validation["unique_gers_ids"]==validation["duplicate_rows_removed"]
    # Independent vector reference built directly from the original source bands.
    arrays=[]; masks=[]
    for rp in (5,20,100):
        with rasterio.open(ROOT/f"data/source/GLB_HS_RP{rp}.tif") as src:
            band=src.read(1,masked=True)
            arrays.append(band.data*src.scales[0]+src.offsets[0])
            masks.append(np.ma.getmaskarray(band))
    a,b,c=arrays
    unknown=(np.logical_or.reduce(masks)|~(np.isfinite(a)&np.isfinite(b)&np.isfinite(c))|
             (a==0)|(b==0)|(c==0)|(a>b+1e-5)|(b>c+1e-5))
    reference=np.where(a>32,0,np.where(b>28,1,np.where(c>25,2,3))).astype(np.uint8)
    reference[unknown]=4
    reference=reference.ravel()
    cell_counts=Counter();cell_rows=0
    with (out/"country-cell-counts.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            n=int(r["buildings"]);cell=int(r["source_cell"])
            assert n>0 and r["hazard_class"] in CLASSES
            if cell>=0:
                assert cell<len(reference)
                assert r["hazard_class"]==CLASSES[int(reference[cell])]
            else:
                assert cell==-1 and r["hazard_class"]=="unknown"
            cell_counts[(r["iso3"],r["hazard_class"])]+=n
            cell_rows+=1
    with (out/"countries.csv").open(newline="") as f: countries=list(csv.DictReader(f))
    with (ROOT/"config/countries.csv").open(encoding="utf-8-sig",newline="") as f:
        roster={r["iso3"] for r in csv.DictReader(f)}
    assert {r["iso3"] for r in countries if r["reporting_group"]=="national"}==roster
    assert len(roster)==195 and len({r["iso3"] for r in countries})==len(countries)
    def check_pct(text,n,d):
        if not d: assert text==""
        else: assert math.isclose(float(text),100*n/d,rel_tol=1e-10,abs_tol=1e-8)
    total=assessed=unknown_count=0;global_classes=Counter();indexed={}
    for r in countries:
        indexed[r["iso3"]]=r
        if r["status"]=="boundary_missing":
            assert r["identified_buildings"]==""
            continue
        assert r["status"]=="processed_mapped_frame"
        n=int(r["identified_buildings"]);v=int(r["assessed_buildings"]);u=int(r["unknown_buildings"])
        assert v+u==n
        assert sum(int(r[cls+"_count"]) for cls in CLASSES)==n
        for cls in CLASSES:
            count=int(r[cls+"_count"])
            assert cell_counts[(r["iso3"],cls)]==count
            check_pct(r[cls+"_percent_identified"],count,n)
            if cls=="unknown": assert r[cls+"_percent_assessed"]==""
            else: check_pct(r[cls+"_percent_assessed"],count,v)
            global_classes[cls]+=count
        check_pct(r["coverage_percent_identified"],v,n)
        check_pct(r["unknown_percent_identified"],u,n)
        total+=n;assessed+=v;unknown_count+=u
    assert total==sum(cell_counts.values())==validation["unique_gers_ids"]
    assert dict(global_classes)==validation["global_class_counts_including_unassigned"]
    with (out/"country-hazard-classes.csv").open(newline="") as f: long_rows=list(csv.DictReader(f))
    assert len(long_rows)==5*len(countries)
    assert len({(r["iso3"],r["hazard_class"]) for r in long_rows})==len(long_rows)
    for r in long_rows:
        parent=indexed[r["iso3"]]
        if parent["status"]=="boundary_missing":
            assert r["building_count"]==""
            continue
        cls=r["hazard_class"];count=int(r["building_count"])
        assert count==int(parent[cls+"_count"])
        n=int(parent["identified_buildings"]);v=int(parent["assessed_buildings"]);u=int(parent["unknown_buildings"])
        check_pct(r["percent_identified"],count,n)
        if cls!="unknown":
            check_pct(r["percent_assessed"],count,v)
            check_pct(r["lower_identified_frame_percent"],count,n)
            check_pct(r["upper_identified_frame_percent"],count+u,n)
    result={"status":"passed","scope":"Complete mapped-source accounting and independent cell-class/export audit; physical accuracy not established",
            "source_fragments":512,"source_rows":validation["source_rows"],"unique_gers_ids":total,
            "assessed_buildings":assessed,"unknown_buildings":unknown_count,
            "global_class_counts_including_unassigned":dict(global_classes),"country_rows":len(countries),
            "main_national_rows":195,"source_cell_rows_checked":cell_rows,
            "missing_roster_boundaries":validation["missing_roster_boundaries"],
            "run_signature":validation["run_signature"],"input_code_sha256":pins["code_sha256"],
            "checks":["512 pinned source fragments accounted","all 16 identity buckets accounted",
                      "country/class/cell/global counts conserve","all source-cell classes match original heat bands",
                      "reported shares and missingness bounds recomputed","195-country roster and null boundary semantics",
                      "export hashes match retained bytes"]}
    (out/"independent-export-audit.json").write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",required=True)
    args=parser.parse_args()
    print(json.dumps(audit(args.work),indent=2))
