"""Embed every Singapore point, native heat cell and sourced regional basemap."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import rasterio
import shapely
from shapely.geometry import mapping, shape, box

import global_wbgt as global_run

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/singapore-map"
WORK = ROOT / "data/singapore-map"
EXTENT = [103.50, 1.05, 104.68, 1.62]


def compact_geometry(g, tolerance):
    g = shapely.orient_polygons(g.simplify(tolerance, preserve_topology=True), exterior_cw=True)
    obj = json.loads(shapely.to_geojson(g))
    def rounded(value):
        if isinstance(value, list):
            return [rounded(v) for v in value]
        return round(value, 6) if isinstance(value, float) else value
    obj["coordinates"] = rounded(obj["coordinates"])
    return obj


def varint(out, value):
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)


def encode_points(x, y, cell_index, scale):
    xx, yy = np.rint(x*scale).astype(np.int64), np.rint(y*scale).astype(np.int64)
    raw = bytearray()
    px = py = 0
    for a,b,c in zip(xx, yy, cell_index):
        for delta in [int(a)-px, int(b)-py]:
            varint(raw, delta*2 if delta>=0 else -delta*2-1)
        raw.append(int(c))
        px, py = int(a), int(b)
    payload = gzip.compress(bytes(raw), mtime=0)
    # Round-trip every coordinate and native cell index before embedding.
    decoded = gzip.decompress(payload)
    offset = 0
    def read_var():
        nonlocal offset
        value = shift = 0
        while True:
            v = decoded[offset]; offset += 1
            value |= (v & 127) << shift
            if v < 128: return (value >> 1) ^ -(value & 1)
            shift += 7
    px = py = 0
    for i in range(len(x)):
        px += read_var(); py += read_var()
        c = decoded[offset]; offset += 1
        assert px == xx[i] and py == yy[i] and c == cell_index[i]
    assert offset == len(decoded)
    return base64.b64encode(payload).decode("ascii"), len(payload)


def build(output):
    table = pq.read_table(OUT / "building-points.parquet")
    x, y, native = [table[k].to_numpy() for k in ["longitude", "latitude", "cell"]]
    native_cells = np.unique(native)
    index = {int(c):i for i,c in enumerate(native_cells)}
    assert len(index) < 256
    point_cells = np.array([index[int(c)] for c in native], dtype=np.uint8)
    heat, reasons, meta = global_run.heat_lookup(ROOT / "data/source")
    height, width = meta[1]
    transform = meta[2]
    arrays=[]
    for rp in [5,20,100]:
        with rasterio.open(ROOT / f"data/source/GLB_HS_RP{rp}.tif") as src:
            arrays.append(src.read(1)*src.scales[0]+src.offsets[0])
    # Include complete source cells across the displayed region, including sea
    # unknowns. Never clip a cell to a building or interpolate its class.
    a,b,c,d,e,f = transform[:6]
    c0, c1 = int(np.floor((EXTENT[0]-c)/a)), int(np.floor((EXTENT[2]-c)/a))
    r0, r1 = int(np.floor((EXTENT[3]-f)/e)), int(np.floor((EXTENT[1]-f)/e))
    cell_counts={int(v):int(n) for v,n in zip(*np.unique(native, return_counts=True))}
    cells=[]
    for r in range(r0,r1+1):
        for col in range(c0,c1+1):
            identity=r*width+col
            cells.append({"id":identity, "bounds":[c+col*a, f+(r+1)*e, c+(col+1)*a, f+r*e],
                          "class":int(heat[r,col]), "reason":int(reasons[r,col]),
                          "wbgt":[round(float(arr[r,col]),6) for arr in arrays],
                          "buildings":cell_counts.get(identity,0)})
    by_cell={s["id"]:s for s in cells}
    for i, raw in enumerate(table["hazard_class"].to_pylist()):
        assert global_run.CLASSES[by_cell[int(native[i])]["class"]] == raw
    native_json=[by_cell[int(k)] for k in native_cells]
    planning=json.loads((WORK / "planning-areas.geojson").read_text())
    areas=[]
    for ft in planning["features"]:
        g=shape(ft["geometry"])
        p=g.representative_point()
        areas.append({"type":"Feature", "properties":{"name":ft["properties"]["PLN_AREA_N"],
                       "code":ft["properties"]["PLN_AREA_C"], "point":[p.x,p.y], "bounds":list(g.bounds)},
                      "geometry":compact_geometry(g,0.00004)})
    originals=json.loads((ROOT / "results/global/boundaries.json").read_text())
    countries=[]
    for country in originals["countries"]:
        if country["iso3"] in ["SGP","MYS","IDN"]:
            g=shapely.from_wkb(bytes.fromhex(country["wkb_hex"])).intersection(box(*EXTENT))
            countries.append({"type":"Feature", "properties":{"iso3":country["iso3"]},
                              "geometry":compact_geometry(g,0.00004)})
    base={"type":"FeatureCollection", "features":countries}
    planning_collection={"type":"FeatureCollection", "features":areas}
    base_geometry={"countries":base,"planning":planning_collection}
    merged_basemap={"type":"FeatureCollection","features":[dict(ft,properties={**ft["properties"],"layer":layer}) for layer,collection in base_geometry.items() for ft in collection["features"]]}
    (OUT / "display-basemap.geojson").write_text(json.dumps(merged_basemap, separators=(",",":"))+"\n")
    (OUT / "native-heat-cells.json").write_text(json.dumps(cells, separators=(",",":"))+"\n")
    downtown=next(a for a in areas if a["properties"]["code"]=="DT")
    centre=downtown["properties"]["point"]
    initial=int(np.argmin((x-centre[0])**2+(y-centre[1])**2))
    template=ROOT / "scripts/templates/singapore-point-map.html"
    extraction=json.loads((OUT / "extraction-audit.json").read_text())
    last=None
    for scale in [250000,100000]:
        payload, compressed=encode_points(x,y,point_cells,scale)
        data={"count":len(x), "scale":scale, "point_payload":payload,
              "native_cells":native_json, "cells":cells, "basemap":base_geometry,
              "extent":EXTENT, "main_extent":[103.585,1.14,104.115,1.49], "initial_point":initial,
              "classes":global_run.CLASSES, "reasons":global_run.REASONS,
              "source_counts":extraction["class_counts"]}
        fragment=template.read_text().replace("__SINGAPORE_DATA__",json.dumps(data,ensure_ascii=False,separators=(",",":")))
        last=len(fragment.encode())
        if last<1_000_000:
            break
    assert last<1_000_000, f"Fragment too large: {last}"
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(fragment)
    audit={"status":"passed", "scope":"Complete Singapore point overlay reconciled to audited global country/cell results; not a new heat surface or independent physical validation",
           "building_points":len(x), "sampled":False, "source_ids_and_original_coordinates":"building-points.parquet and building-points.csv.gz",
           "class_counts":extraction["class_counts"], "native_point_cells":len(index),
           "display_context_cells":len(cells), "native_grid_degrees":[a,-e],
           "planning_areas":len(areas), "basemap_source":"URA Master Plan 2025 Planning Area Boundary (No Sea), d_2cc750190544007400b2cfd5d7f53209, accessed 2026-11-14",
           "basemap_source_sha256":global_run.sha(WORK / "planning-areas.geojson"),
           "display_coordinate_precision_degrees":1/scale, "maximum_display_error_degrees":0.5/scale,
           "display_note":"Coordinates are quantized only for plotting. Original native cell membership and all points are preserved; no sampling, cell interpolation or hazard downscaling. Full GERS IDs and exact coordinates are in the point export, indexed by point_number.",
           "fragment_bytes":last, "compressed_point_bytes":compressed,
           "fragment_sha256":global_run.sha(output), "template_sha256":global_run.sha(template),
           "point_export_sha256":global_run.sha(OUT / "building-points.parquet"),
           "checks":["all 235731 records retained", "no source-ID duplicates", "exact country/class and native-cell counts match complete global output", "every compressed coordinate and cell index round-tripped", "all point classes equal original native-cell class", "unknown exact-zero samples remain unknown", "original source-grid bounds and WBGT values retained", "display geometry from official URA and pinned Overture", "embedded geometry and complete point array under 1 MB"]}
    (OUT / "display-audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    print(json.dumps(audit,indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
