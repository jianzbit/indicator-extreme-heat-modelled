"""Launch one six-hour, no-ingress EC2 worker with private scoped S3 transfers.

Requires the user's explicitly authorized global run and AWS credentials in the
local SDK credential chain. Never sends account credentials to the worker.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import tarfile
import time

import boto3
from botocore.config import Config

ROOT = Path(__file__).resolve().parents[1]
REGION = "us-west-2"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--plan", choices=["global32", "free-tier-benchmark", "free-tier-global"], default="global32")
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    state = ROOT / "data/infrastructure"
    small = args.plan != "global32"
    benchmark = args.plan == "free-tier-benchmark"
    hours = 1 if benchmark else (18 if small else 6)
    if small:
        state = state / args.plan
    if args.attempt != 1:
        state = state / f"attempt-{args.attempt}"
    state.mkdir(parents=True, exist_ok=True)
    receipt_path = state / "launch-receipt.json"
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if receipt.get("instance_id"):
            print(json.dumps(receipt, indent=2))
            return
    else:
        receipt = {"client_token": "wbgt-20261114-" + hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:16],
                   "plan": args.plan, "region": REGION,
                   "instance_type": "m7i-flex.large" if small else "c7i.8xlarge", "max_hours": hours,
                   "compute_usd_per_hour": 0.09576 if small else 1.428,
                   "max_instance_time_usd": round(0.09576*hours,6) if small else 8.568,
                   "root_gib": 40 if benchmark else 400,
                   "network_ingress": "none", "worker_credentials": "none"}
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    # Package public-source bytes and code, excluding credentials and all infrastructure state.
    archive = state / "task.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for relative in ["scripts", "config", "requirements.txt", "docs/INDICATOR_CARD.md", "docs/GLOBAL_RUN_SPEC.md"]:
            tar.add(ROOT / relative, arcname=relative, filter=lambda info: None if "__pycache__" in info.name else info)
        for rp in (5,20,100):
            relative = f"data/source/GLB_HS_RP{rp}.tif"
            tar.add(ROOT / relative, arcname=relative)
        for relative in ["data/source/global", "data/global-preparation/boundaries.json"]:
            tar.add(ROOT / relative, arcname=relative)
    receipt["task_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    receipt["task_bytes"] = archive.stat().st_size
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    if not args.launch:
        print(json.dumps(receipt, indent=2))
        return
    session = boto3.Session(region_name=REGION)
    account = session.client("sts").get_caller_identity()["Account"]
    s3 = session.client("s3", config=Config(signature_version="s3v4"),
                        endpoint_url=f"https://s3.{REGION}.amazonaws.com")
    ec2 = session.client("ec2")
    suffix = receipt["client_token"][-16:]
    bucket = f"wbgt-global-{account}-{suffix}"
    receipt["bucket"] = bucket
    if not receipt.get("bucket_created"):
        s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})
        s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration={
            "BlockPublicAcls": True, "IgnorePublicAcls": True,
            "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
        s3.put_bucket_encryption(Bucket=bucket, ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]})
        receipt["bucket_created"] = True
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    s3.upload_file(str(archive), bucket, "input/task.tar.gz")
    s3.put_object(Bucket=bucket, Key="output/progress.json", Body=b'{"worker_state":"launching"}')
    def signed(operation, key):
        return s3.generate_presigned_url(operation, Params={"Bucket":bucket,"Key":key}, ExpiresIn=(hours+1)*3600)
    transfer = {"progress_put_url": signed("put_object", "output/progress.json"),
                "result_put_url": signed("put_object", "output/global-output.tar.gz"),
                "workers": 1 if small else 20, "fragment_limit": 1 if benchmark else None,
                "dedup_memory": "2GB" if small else "32GB", "dedup_threads": 2 if small else 16,
                "max_run_seconds": 2700 if benchmark else (hours*3600-1800)}
    task_url = signed("get_object", "input/task.tar.gz")
    transfer_b64 = base64.b64encode(json.dumps(transfer).encode()).decode()
    task_b64 = base64.b64encode(task_url.encode()).decode()
    # URLs stay in the private EC2 user data and untracked mode-0600 runtime config.
    userdata = f'''#!/bin/bash
set -eu
umask 077
shutdown -h +{hours*60}
trap 'shutdown -h now' EXIT
mkdir -p /opt/wbgt
python3 - <<'EARLY'
import base64,json,urllib.request
config=json.loads(base64.b64decode('{transfer_b64}'))
data=json.dumps({{'worker_state':'bootstrapping','os_shutdown_timer_scheduled':True}}).encode()
request=urllib.request.Request(config['progress_put_url'],data=data,method='PUT')
with urllib.request.urlopen(request,timeout=30) as response: response.read()
EARLY
dnf install -y python3.12 python3.12-pip >/opt/wbgt/install.log 2>&1
python3.12 - <<'BOOT'
import base64,urllib.request
url=base64.b64decode('{task_b64}').decode()
with urllib.request.urlopen(url,timeout=180) as r: data=r.read()
open('/opt/wbgt/task.tar.gz','wb').write(data)
open('/opt/wbgt/transfers.json','wb').write(base64.b64decode('{transfer_b64}'))
BOOT
tar -xzf /opt/wbgt/task.tar.gz -C /opt/wbgt
python3.12 -m venv /opt/wbgt/venv
/opt/wbgt/venv/bin/pip install -r /opt/wbgt/requirements.txt >>/opt/wbgt/install.log 2>&1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
/opt/wbgt/venv/bin/python /opt/wbgt/scripts/cloud_entrypoint.py --transfer-config /opt/wbgt/transfers.json
'''
    subnets = ec2.describe_subnets(Filters=[{"Name":"default-for-az","Values":["true"]}])["Subnets"]
    subnet = next(s for s in subnets if s["AvailabilityZone"] == "us-west-2a")
    if not receipt.get("security_group_id"):
        sg = ec2.create_security_group(GroupName="wbgt-"+suffix, Description="No inbound access; bounded WBGT worker",
                                       VpcId=subnet["VpcId"])["GroupId"]
        receipt["security_group_id"] = sg
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    ami = session.client("ssm").get_parameter(Name="/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64")["Parameter"]["Value"]
    params = {"ImageId":ami,"InstanceType":receipt["instance_type"],"MinCount":1,"MaxCount":1,
              "ClientToken":receipt["client_token"],"UserData":userdata,
              "InstanceInitiatedShutdownBehavior":"terminate",
              "MetadataOptions":{"HttpEndpoint":"enabled","HttpTokens":"required","HttpPutResponseHopLimit":1},
              "NetworkInterfaces":[{"DeviceIndex":0,"SubnetId":subnet["SubnetId"],
                                    "Groups":[receipt["security_group_id"]],"AssociatePublicIpAddress":True}],
              "BlockDeviceMappings":[{"DeviceName":"/dev/xvda","Ebs":{"VolumeSize":receipt["root_gib"],"VolumeType":"gp3",
                                      "Throughput":125 if small else 250,"Iops":3000 if small else 6000,
                                      "Encrypted":True,"DeleteOnTermination":True}}],
              "TagSpecifications":[{"ResourceType":"instance","Tags":[
                  {"Key":"Name","Value":"wbgt-"+args.plan+"-20261114"},
                  {"Key":"Indicator","Value":"p-1057ea4f934b286c7612"},
                  {"Key":"MaxRuntimeHours","Value":str(receipt["max_hours"])}]}]}
    result = ec2.run_instances(**params)["Instances"][0]
    receipt.update(instance_id=result["InstanceId"],ami=ami,launched_at=result["LaunchTime"].isoformat(),
                   subnet_id=subnet["SubnetId"],progress_key="output/progress.json",
                   result_key="output/global-output.tar.gz")
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
