"""Freeze official release manifests, with resumable bounded retrieval."""
import concurrent.futures
import hashlib
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "2026-10-21.0"
OUT = ROOT / "data/source/global"


def get(url, path):
    if path.exists():
        return json.loads(path.read_bytes())
    last = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=40) as response:
                body = response.read()
            result = json.loads(body)
            path.write_bytes(body)
            return result
        except Exception as exc:
            last = exc
            time.sleep(min(2 ** attempt, 15))
    raise RuntimeError(f"Source retrieval failed: {url}") from last


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for theme, kind in [("buildings", "building"), ("divisions", "division_area")]:
        url = f"https://stac.overturemaps.org/{RELEASE}/{theme}/{kind}/collection.json"
        path = OUT / f"{kind}-collection.json"
        collection = get(url, path)
        links = [x["href"] for x in collection["links"] if x["rel"] == "item"]

        def item(url):
            identity = url.rsplit("/", 1)[1].removesuffix(".json")
            path = OUT / f"{kind}-{identity}.json"
            data = get(url, path)
            asset = data["assets"]["aws"]
            return {"id": data["id"], "bbox": data["bbox"], "url": asset["href"],
                    "bytes": asset.get("file:size"),
                    "rows": data.get("properties", {}).get("num_rows"),
                    "stac_item_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            files = list(pool.map(item, links))
        manifest = {"release": RELEASE, "type": kind, "rows": collection["table:row_count"],
                    "collection_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "files": files}
        if any(f["rows"] is None for f in files):
            raise ValueError("Missing per-fragment source row count")
        if sum(f["rows"] for f in files) != manifest["rows"]:
            raise ValueError("Catalog and fragment row counts differ")
        (OUT / f"{kind}-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        print(json.dumps({"kind": kind, "files": len(files), "rows": manifest["rows"],
                          "bytes": sum(f["bytes"] for f in files)}), flush=True)


if __name__ == "__main__":
    main()
