"""Build confirm roster from measured development envelope, before any phase-2 read."""
import argparse
import json
from pathlib import Path
from .graphs import ROOT, STREAMS, sha
from .run import source_hash, write_json


def plan(pilot_file):
    pilot=json.loads(pilot_file.read_text())
    assert pilot['phase']==1 and pilot['mean_pooled_active_fraction_alignment_gain']>=.05
    pp=pilot['recommended_production']
    specs=[]
    rows=[('dispersed',d,pp['regular_graphs_per_anchor'],pp['anchor_reps_per_graph'][str(d)]) for d in (8,48)]
    rows.extend([('dispersed',16,4,512),('dispersed',32,4,512),
                 ('assortative',48,pp['assortative_d48_graphs'],pp['assortative_d48_reps_per_design']),
                 ('assortative',8,4,512)])
    for family,degree,count,reps in rows:
        for i in range(count):
            designs=['node'] if family=='dispersed' else ['node','aligned','shuffled']
            specs.append(dict(graph=f'{family}_{degree:02d}_{i}',family=family,key=200+len(specs),n=4096,d=degree,
                              designs=designs,reps=dict.fromkeys(designs,reps),
                              curvature=family=='dispersed' and degree in (8,48),stress=family=='assortative' and degree==48))
    for key,name in [(1000,'stanford3'),(1001,'snap')]:
        d=['node','aligned','shuffled']
        specs.append(dict(graph=name,key=key,family='public',designs=d,reps=dict.fromkeys(d,pp['public_reps_per_design']),
                          degree_slopes=True,stress=name=='stanford3'))
    return dict(phase=2,source_sha256=source_hash(),pilot_receipt_sha256=sha(pilot_file),root_seed=ROOT,streams=STREAMS,
                protocol='idea-repo d52b5d0bd6c58879d9d3fb4b4fc271635f7f8eb2 plus pre-confirm analysis lock',
                shard_size=256,graphs=specs)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--pilot',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    a=cli.parse_args()
    write_json(a.out,plan(a.pilot))
