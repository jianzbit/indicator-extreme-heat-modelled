"""Watch the current task's cloud result, then fetch and audit its private export.

This is an ongoing execution controller, not a recurring scheduled task.
No signed URL or account credential is printed or sent to the worker.
"""
import argparse
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import time

import boto3

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--receipt',required=True)
    parser.add_argument('--output',default='results/global')
    args=parser.parse_args()
    path=Path(args.receipt)
    r=json.loads(path.read_text())
    s3=boto3.client('s3',region_name=r['region'])
    ec2=boto3.client('ec2',region_name=r['region'])
    deadline=datetime.fromisoformat(r['launched_at'])+timedelta(hours=r['max_hours'],minutes=5)
    last=None
    failures=0
    terminated_observations=0
    while True:
        try:
            status=json.loads(s3.get_object(Bucket=r['bucket'],Key=r['progress_key'])['Body'].read())
            safe={k:status[k]for k in ['worker_state','phase','completed_fragments','total_fragments',
                  'processed_source_rows','completed_buckets','total_buckets','elapsed_seconds',
                  'compact_outputs_transferred']if k in status}
            if safe!=last:
                print(json.dumps(safe),flush=True)
                last=safe
            path.with_name('watch-status.json').write_text(json.dumps(status,indent=2)+'\n')
            failures=0
            if status.get('worker_state')in('completed','failed')and status.get('compact_outputs_transferred'):
                destination=ROOT/args.output
                destination.mkdir(parents=True,exist_ok=True)
                archive=path.parent/'global-output.tar.gz'
                s3.download_file(r['bucket'],r['result_key'],str(archive))
                with tarfile.open(archive)as tar:tar.extractall(destination,filter='data')
                if status['worker_state']=='failed':
                    print(json.dumps({'status':'execution_failed','diagnostics':str(destination)}),flush=True)
                    return 2
                result=subprocess.run([sys.executable,str(ROOT/'scripts/validate_global_export.py'),
                                       '--work',str(destination)],capture_output=True,text=True)
                (destination/'export-audit.log').write_text(result.stdout+result.stderr)
                print(result.stdout,flush=True)
                if result.returncode:
                    print(result.stderr,flush=True)
                    return result.returncode
                print(json.dumps({'status':'global_export_downloaded_and_audited','output':str(destination)}),flush=True)
                return 0
            instance=ec2.describe_instances(InstanceIds=[r['instance_id']])['Reservations'][0]['Instances'][0]
            if instance['State']['Name']=='terminated':
                terminated_observations+=1
                if terminated_observations<3:
                    time.sleep(10)
                    continue
                print(json.dumps({'status':'terminated_without_complete_transfer','last_progress':safe}),flush=True)
                return 3
            terminated_observations=0
        except Exception as exc:
            failures+=1
            print(json.dumps({'status':'temporary_progress_read_error','error_type':type(exc).__name__,
                              'consecutive_errors':failures}),flush=True)
            if failures>=10:
                return 4
        if datetime.now(timezone.utc)>deadline:
            print(json.dumps({'status':'worker_deadline_passed; inspect exact instance and retained result'}),flush=True)
            return 5
        time.sleep(55)


if __name__=='__main__':
    raise SystemExit(main())
