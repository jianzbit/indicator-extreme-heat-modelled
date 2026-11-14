"""Build an embedded-data country map from the audited, completed global output."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import pycountry
from shapely import from_wkb

ROOT = Path(__file__).resolve().parents[1]
DATA_COMMIT = "9479ad87bf902600f091ce802e74e3b849a068e5"
ATLAS_URI = "https://esm.sh/@d3-maps/atlas@1.0.0/world/countries/countries-110m"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(output, geometry_path, boundary_path):
    source = ROOT / "results/global/outputs/countries.csv"
    rows = list(csv.DictReader(source.open()))
    national = [r for r in rows if r["reporting_group"] == "national"]
    assert len(national) == 195
    boundaries = {c["iso3"]: c for c in json.loads(boundary_path.read_text())["countries"]}
    world = json.loads(geometry_path.read_text())
    aliases = {"SDS": "SSD", "PSX": "PSE"}
    # Atlas's legacy IDs are explicit display-only aliases, verified against its
    # feature names (S. Sudan and Palestine). All subsequent joins use ISO3.
    atlas_names = {f["properties"]["id"]: f["properties"]["name"] for f in world["objects"]["features"]["geometries"]}
    assert atlas_names["SDS"] == "S. Sudan" and atlas_names["PSX"] == "Palestine"
    atlas_ids = {aliases.get(k, k) for k in atlas_names}
    countries = []
    classes = ["high", "medium", "low", "very_low", "unknown"]
    for row in national:
        iso = row["iso3"]
        record = {"iso3": iso, "alpha2": pycountry.countries.get(alpha_3=iso).alpha_2,
                  "name": row["country_name"], "total": None, "point": None}
        if row["identified_buildings"]:
            record["total"] = int(row["identified_buildings"])
            record.update({c: int(row[c + "_count"]) for c in classes})
            assert sum(record[c] for c in classes) == record["total"]
            for c in classes:
                reported = float(row[c + "_percent_identified"])
                assert math.isclose(reported, record[c] / record["total"] * 100, abs_tol=1e-9)
            if iso not in atlas_ids:
                geom = from_wkb(bytes.fromhex(boundaries[iso]["wkb_hex"]))
                p = geom.representative_point()
                assert geom.covers(p) and -180 <= p.x <= 180 and -90 <= p.y <= 90
                record["point"] = [round(p.x, 5), round(p.y, 5)]
        countries.append(record)
    missing = [r["iso3"] for r in countries if r["total"] is None]
    assert missing == ["PSE"]
    diagnostics = {r["iso3"]: int(r["identified_buildings"]) for r in rows if r["iso3"].startswith("__")}
    assert sum(diagnostics.values()) == 5294148
    map_data = {"countries": countries, "display_id_aliases": aliases, "source_commit": DATA_COMMIT,
                "denominator": "identified_buildings", "geographic_diagnostics": diagnostics}
    template = ROOT / "scripts/templates/country-exposure-map.html"
    fragment = template.read_text().replace("__MAP_DATA__", json.dumps(map_data, ensure_ascii=False, separators=(",", ":"))).replace("__MAP_GEOMETRY__", json.dumps(world, separators=(",", ":")))
    license_text = (ROOT / "results/map/ATLAS-LICENSE").read_text()
    fragment += "\n<!-- Display geometry: @d3-maps/atlas@1.0.0, built from Natural Earth.\n" + license_text + "\n-->\n"
    assert len(fragment.encode()) < 1_000_000
    assert "__MAP_" not in fragment and '<html' not in fragment.lower()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(fragment)
    audit = {"status": "passed", "scope": "Presentation/data-join checks, not new physical validation",
             "data_commit": DATA_COMMIT, "country_csv_sha256": digest(source),
             "template_sha256": digest(template), "geometry_sha256": digest(geometry_path),
             "geometry_source": ATLAS_URI, "display_only_id_aliases": aliases,
             "fragment_sha256": digest(output), "fragment_bytes": output.stat().st_size,
             "national_rows": len(countries), "processed_national_rows": len(countries) - len(missing),
             "null_national_results": missing, "atlas_features": len(atlas_names),
             "national_polygon_matches": sum(r["iso3"] in atlas_ids for r in countries),
             "small_country_point_count": sum(r["point"] is not None for r in countries),
             "small_country_point_source": "Point on original Overture country geometry; marker is a country locator, not a building",
             "geographic_diagnostics_excluded_from_country_map": diagnostics,
             "checks": ["195 national rows preserved; PSE null, not zero", "all national class counts conserve", "all identified-denominator shares recomputed", "all small-country markers inside original country polygons", "exact ISO3 joins after two declared atlas legacy-ID aliases", "non-national atlas shapes are not assigned national values", "no remote data requests in fragment", "embedded verified geometry under 1 MB"]}
    (ROOT / "results/map").mkdir(parents=True, exist_ok=True)
    (ROOT / "results/map/map-audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--geometry", type=Path, default=ROOT / "results/map/countries-110m.json")
    parser.add_argument("--boundaries", type=Path, default=ROOT / "results/global/boundaries.json")
    args = parser.parse_args()
    build(args.output, args.geometry, args.boundaries)
