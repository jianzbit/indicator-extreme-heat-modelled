"""Enforce a task-owned EC2 deadline independently of guest bootstrap success."""
import argparse
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import time

import boto3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", required=True)
    args = parser.parse_args()
    path = Path(args.receipt)
    receipt = json.loads(path.read_text())
    deadline = datetime.fromisoformat(receipt["launched_at"]) + timedelta(hours=receipt["max_hours"])
    client = boto3.client("ec2", region_name=receipt["region"])
    while True:
        instance = client.describe_instances(InstanceIds=[receipt["instance_id"]])["Reservations"][0]["Instances"][0]
        if instance.get("ClientToken") != receipt["client_token"]:
            raise ValueError("Refuse to act on an instance outside this exact launch receipt")
        state = instance["State"]["Name"]
        status = {"instance_id":receipt["instance_id"],"state":state,
                  "deadline_utc":deadline.isoformat(),"checked_at":datetime.now(timezone.utc).isoformat()}
        if state in ("shutting-down", "terminated"):
            status["guard_complete"] = True
            path.with_name("guard-status.json").write_text(json.dumps(status,indent=2)+'\n')
            print(json.dumps(status),flush=True)
            return
        if datetime.now(timezone.utc) >= deadline:
            client.terminate_instances(InstanceIds=[receipt["instance_id"]])
            status["termination_requested_by_guard"] = True
        path.with_name("guard-status.json").write_text(json.dumps(status,indent=2)+'\n')
        time.sleep(30)


if __name__ == "__main__":
    main()
