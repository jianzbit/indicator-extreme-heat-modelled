"""Supervise one bounded worker and transfer compact outputs using scoped URLs.

The untracked transfer configuration contains short-lived signed URLs. It must
never be committed or printed. The worker receives no AWS account credentials.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def put(url, payload):
    last = None
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, data=payload, method="PUT")
            with urllib.request.urlopen(request, timeout=120) as response:
                response.read()
            return
        except Exception as exc:
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("Scoped output transfer failed") from last


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transfer-config", required=True)
    args = parser.parse_args()
    transfer = json.loads(Path(args.transfer_config).read_text())
    work = ROOT / "data/global-run"
    work.mkdir(parents=True, exist_ok=True)
    # Reuse the locally verified, fingerprinted original country geometry.
    source = ROOT / "data/global-preparation/boundaries.json"
    if not (work / "boundaries.json").exists():
        (work / "boundaries.json").write_bytes(source.read_bytes())
    log_path = work / "run.log"
    start = time.time()
    with log_path.open("wb") as log:
        command = [sys.executable, str(ROOT / "scripts/global_wbgt.py"),
                   "--work", str(work), "--workers", str(transfer.get("workers", 20))]
        if transfer.get("fragment_limit"):
            command += ["--fragment-limit", str(transfer["fragment_limit"])]
        env = dict(os.environ, WBGT_DEDUP_MEMORY=transfer.get("dedup_memory", "32GB"),
                   WBGT_DEDUP_THREADS=str(transfer.get("dedup_threads", 16)))
        proc = subprocess.Popen(command, env=env,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        while proc.poll() is None:
            if time.time()-start > transfer.get("max_run_seconds", 19800):
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                break
            status = {"worker_state": "running", "elapsed_seconds": time.time()-start}
            progress = work / "progress.json"
            if progress.exists():
                status.update(json.loads(progress.read_text()))
            status["log_tail"] = log_path.read_bytes()[-4000:].decode(errors="replace")
            put(transfer["progress_put_url"], json.dumps(status).encode())
            time.sleep(30)
    status = {"worker_state": "completed" if proc.returncode == 0 else "failed",
              "return_code": proc.returncode, "elapsed_seconds": time.time()-start}
    if (work / "progress.json").exists():
        status.update(json.loads((work / "progress.json").read_text()))
    status["log_tail"] = log_path.read_bytes()[-6000:].decode(errors="replace")
    archive = ROOT / "data/global-output.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name in ["outputs", "aggregation", "pins.json", "boundaries.json", "progress.json",
                     "fragment-receipts.json", "run.log"]:
            path = work / name
            if path.exists():
                tar.add(path, arcname=name)
        # Preserve finished fragment receipts even if the whole scan failed.
        if not (work / "fragment-receipts.json").exists():
            for path in sorted((work / "shards").glob("*/receipt.json")):
                tar.add(path, arcname="fragment-checkpoints/" + path.parent.name + ".json")
    put(transfer["result_put_url"], archive.read_bytes())
    status["compact_outputs_transferred"] = True
    put(transfer["progress_put_url"], json.dumps(status).encode())
    print(json.dumps({k:v for k,v in status.items() if k != "log_tail"}), flush=True)


if __name__ == "__main__":
    main()
