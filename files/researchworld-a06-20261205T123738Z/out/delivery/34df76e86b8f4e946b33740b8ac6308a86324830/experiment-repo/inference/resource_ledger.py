"""Archive the study's resource measurements without machine-specific paths.

Input: the JSON printed by `ht-resource status local-compute` at the end of
this study. This supplement is not required for a standalone rerun: the
native scorer independently emits per-process telemetry in every run.
"""
import argparse
import json
from pathlib import Path


def stage(note):
    if note.startswith(('Frozen real inference','Main QA')):
        return 'test_inference'
    if note.startswith('Controlled'):
        return 'synthetic_replay'
    if note.startswith('Synthetic summaries'):
        return 'synthetic_summary_verification'
    if note.startswith(('Real replay','Combined summary','Real summaries')):
        return 'real_replay_summary_verification'
    if 'pilot' in note or 'validation' in note or 'Validation' in note:
        return 'technical_checks'
    return 'other'


def ledger(doc):
    attempts=[]
    for j in doc.get('ended',[])+doc.get('tracked',[]):
        typ=stage(j['note'])
        if typ=='other':
            continue
        attempts.append(dict(stage=typ,note=j['note'],state=j['state'],
                             launched_unix_utc=j['created_at'],
                             closed_unix_utc=j.get('closed_at'),
                             tracked_running_s=j.get('ran'),
                             tracked_cpu_s=j.get('spend')))
    attempts.sort(key=lambda z:z['launched_unix_utc'])
    totals={}
    for typ in sorted({a['stage'] for a in attempts}):
        rows=[a for a in attempts if a['stage']==typ]
        closed=[a['closed_unix_utc'] for a in rows]
        totals[typ]=dict(attempts=len(rows),successful=sum(a['state']=='succeeded' for a in rows),
                         tracked_cpu_s=sum(a['tracked_cpu_s'] or 0 for a in rows),
                         attempts_with_cpu_accounting=sum(a['tracked_cpu_s'] is not None for a in rows),
                         launch_to_last_close_s=max(closed)-rows[0]['launched_unix_utc'] if all(closed) else None)
    return {'definition':'Job-level resource measurements, including tracked stopped or duplicate attempts; elapsed launch-to-close includes scheduling/checks. Native per-scorer successful measurements are recorded separately and should not be added to these job-level totals. Missing tracked values are null, not measurements of zero.',
           'totals':totals,'attempts':attempts}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('status_json',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    data=json.loads(a.status_json.read_text())
    a.output.write_text(json.dumps(ledger(data),sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main()
