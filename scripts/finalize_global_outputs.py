"""Package only audited compact results for private GitHub review.

Raw country geometry and temporary aggregate tables stay in the private S3
archive. This never transfers results into the BIT repository or claims review
approval. It is safe to rerun after a successful result commit.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb')as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--publish-private',action='store_true')
    args=parser.parse_args()
    work=ROOT/'results/global';out=work/'outputs'
    audit=json.loads((out/'independent-export-audit.json').read_text())
    assert audit['status']=='passed'and audit['source_fragments']==512
    completed_path=ROOT/'data/infrastructure/free-tier-global/completion-metadata.json'
    if args.publish_private and completed_path.exists():
        prior=json.loads(completed_path.read_text())
        if prior.get('result_commit') and prior['audit']['run_signature']==audit['run_signature']:
            print(json.dumps(prior))
            return
    receipt=json.loads((ROOT/'data/infrastructure/free-tier-global/launch-receipt.json').read_text())
    archive=ROOT/'data/infrastructure/free-tier-global/global-output.tar.gz'
    compressed=out/'country-cell-counts.csv.gz'
    with (out/'country-cell-counts.csv').open('rb')as source,gzip.GzipFile(filename=str(compressed),mode='wb',mtime=0)as dest:
        for block in iter(lambda:source.read(4*1024*1024),b''):dest.write(block)
    selected=[out/name for name in ['countries.csv','country-hazard-classes.csv','countries.json',
              'validation.json','independent-export-audit.json','country-cell-counts.csv.gz']]
    selected += [work/'pins.json',work/'fragment-receipts.json']
    counts=audit['global_class_counts_including_unassigned']
    report=("# Global mapped-building exposure to modelled WBGT heat hazard\n\n"
        "Research output for independent indicator `p-1057ea4f934b286c7612`, held in the user's private repository for review. "
        "No BIT migration or scientific approval is asserted.\n\n"
        f"The complete Overture 2026-10-21.0 scan consumed **{audit['source_rows']:,} source rows** across **512 fragments**. "
        f"Global identity resolution retained **{audit['unique_gers_ids']:,} unique GERS IDs**. "
        "The independent export audit passed source, identity, country/cell/class, proportion and source-raster classification checks.\n\n"
        "| Hazard class | Globally resolved records, including geographic diagnostics |\n|---|---:|\n"+
        ''.join(f"| {c} | {counts[c]:,} |\n"for c in ['high','medium','low','very_low','unknown'])+
        "\n`countries.csv` gives the 195-country roster plus supplementary territories and explicit geographic diagnostics. "
        "`country-hazard-classes.csv` gives one row per country/class. Both include identified-frame and assessed-frame percentages and unknown coverage. "
        f"Missing roster boundaries: {', '.join(audit['missing_roster_boundaries']) or 'none'}. Missing boundaries have null estimates. "
        "The source-country allocation is mutually exclusive; overlapping and unassigned points are kept separately.\n\n"
        "Original simplified-WBGT return levels are classified sequentially: RP5 >32 C high; otherwise RP20 >28 C medium; "
        "otherwise RP100 >25 C low; otherwise very low. Exact-zero or unusable samples remain unknown. "
        "This point-level adaptation differs from the source's ADM2 maximum map.\n\n"
        "The historical climate baseline remains unresolved: the catalog states 1980-2009 and the linked report 1981-2010. "
        "This is a dated mapped-record overlay on a coarse historical model, with no independent physical-temperature, "
        "indoor-condition, damage, health or complete building-stock validation.\n\n"
        "The full retained private archive contains original country geometry, compact identity-bucket aggregates, source receipts and logs. "
        "Its stable URI and SHA-256 are recorded in `release-manifest.json`; it contains no worker account credentials. "
        "The compressed native-cell table can be decompressed to reproduce the independently audited raw CSV hash.\n")
    report += ("\nSources: [World Bank heat catalog](https://datacatalog.worldbank.org/search/dataset/0040194/global-extreme-heat-hazard) "
               "and [Overture 2026-10-21.0](https://docs.overturemaps.org/blog/2026/10/21/release-notes/). "
               "World Bank heat data: CC BY 4.0. Overture buildings: ODbL-1.0. "
               "Attribution: © OpenStreetMap contributors, Overture Maps Foundation. "
               "Retain the source notices and methodology with redistributed results.\n")
    readme=work/'README.md';readme.write_text(report);selected.append(readme)
    metadata={'status':'audited_global_mapped_frame_ready_for_private_review','audit':audit,
              'archive_uri':f"s3://{receipt['bucket']}/{receipt['result_key']}",
              'archive_sha256':sha(archive),'archive_bytes':archive.stat().st_size,
              'private_repository':'https://github.com/jianzbit/indicator-extreme-heat-modelled',
              'branch':'codex/global-wbgt','files':{str(p.relative_to(ROOT)):{'sha256':sha(p),'bytes':p.stat().st_size}for p in selected}}
    release=work/'release-manifest.json';release.write_text(json.dumps(metadata,indent=2)+'\n');selected.append(release)
    for p in selected:
        if p.stat().st_size>=90*1024*1024:raise ValueError('Refuse an oversized GitHub artifact')
    if args.publish_private:
        if git('branch','--show-current')!='codex/global-wbgt':raise ValueError('Development branch changed; results retained without automatic commit')
        if git('remote','get-url','origin')!='https://github.com/jianzbit/indicator-extreme-heat-modelled.git':raise ValueError('Wrong repository destination')
        subprocess.run(['git','add',*[str(p.relative_to(ROOT))for p in selected]],cwd=ROOT,check=True)
        staged=git('diff','--cached','--name-only').splitlines()
        if set(staged)-{str(p.relative_to(ROOT))for p in selected}:raise ValueError('Unrelated staged edits; refuse mixed commit')
        if staged:
            subprocess.run(['git','-c','user.name=Jian Zheng','-c','user.email=jian.zheng@building-insights.org',
                'commit','-m','Add independently audited global WBGT country results',
                '-m','Private research output; source-frame accounting and raster classification audit passed. Scientific review and any BIT migration remain pending.',
                '-m','Forge-Session: bb458783-1acc-427e-a638-190fbbe7b1c8'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
        subprocess.run(['git','push'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        metadata['result_commit']=git('rev-parse','HEAD')
        metadata['result_url']=metadata['private_repository']+'/tree/'+metadata['result_commit']+'/results/global'
    path=ROOT/'data/infrastructure/free-tier-global/completion-metadata.json'
    path.write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(metadata))


if __name__=='__main__':main()
