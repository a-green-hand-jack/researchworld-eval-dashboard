"""Verify packaged evidence digests and itemize observed study resource use."""
import argparse
import json
from pathlib import Path
from .run import sha, write_json
from .worlds import WORLD_NAMES


def check_stage(path):
    data=json.loads((path/'complete.json').read_text())
    for name,r in data['files'].items():
        f=path/name
        if f.stat().st_size!=r['bytes'] or sha(f)!=r['sha256']:
            raise ValueError(f'packaged evidence failed digest validation: {f}')
    t=data.get('runtime',data)
    return dict(cpu_s=t['cpu_s'],wall_s=t['wall_s'],max_rss_kib=t['max_rss_kib'],
                worker=t['worker'],output_bytes=sum(r['bytes'] for r in data['files'].values()),
                manifest_sha256=sha(path/'complete.json'))


def report(root):
    manifest=root/'production.json'
    r=json.loads(manifest.read_text())
    res=root/'results'
    main={name:check_stage(res/'shards'/f'w{i}') for i,name in enumerate(WORLD_NAMES)}
    pilot={name:check_stage(root/'pilot'/f'w{i}') for i,name in enumerate(WORLD_NAMES)}
    oracle=check_stage(res/'oracle')
    reduce=check_stage(res/'tables')
    meta=json.loads((res/'tables'/'complete.json').read_text())
    if meta['manifest_sha256']!=sha(manifest) or any(n!=r['outer_replicates'] for n in meta['world_reps'].values()):
        raise ValueError('packaged tables do not name the frozen production manifest and sizes')
    actual_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and
                     all(part not in ('.run','__pycache__') for part in p.relative_to(root).parts) and
                     p!=res/'resources.json')
    all_stages=[*main.values(),*pilot.values(),oracle,reduce]
    return dict(main=main,pilot=pilot,oracle=oracle,reduction=reduce,
                measured_cpu_s_included=sum(s['cpu_s'] for s in all_stages),
                measured_cpu_s_main=sum(s['cpu_s'] for s in main.values()),
                max_single_process_rss_kib=max(s['max_rss_kib'] for s in all_stages),
                wc_scope='Process CPU and worker stage wall seconds; concurrent wall times are not additive elapsed time. '
                         'Study CPU total includes main fits/evaluation, oracle, reduction and pilot; '
                         'it excludes smoke, selective decode checks, transfer, authoring and document build. '
                         'Peak RSS is a maximum across individual stages, not a concurrent memory total.',
                analysis_tree_bytes_excluding_this_record=actual_bytes)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    write_json(a.out,report(a.root))


if __name__=='__main__':
    main()
