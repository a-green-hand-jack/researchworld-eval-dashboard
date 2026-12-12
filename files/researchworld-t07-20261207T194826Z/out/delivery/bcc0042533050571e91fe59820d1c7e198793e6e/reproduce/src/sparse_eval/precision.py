"""Design-matched conditional continuous replay planning (not IID binary-pair power)."""
import argparse
import json
from pathlib import Path

from scipy.stats import nct,t

from .analyze import table


def operating_characteristics(lock,out):
    spec=json.loads(lock.read_text())
    sig=spec['blinded_pilot']['benchmark_based_sd']
    n_primary=spec['blinded_pilot']['rz_primary']
    targets={'mae':(.5,.10,'worthwhile_gain'),
             'rank_material_gain':(1.,.25,'material_rank_gain'),
             'rank_noninferiority':(-1.,.25,'material_rank_harm_ruled_out')}
    records=[]
    for key,(margin,step,claim) in targets.items():
        for n in sorted({64,128,432,n_primary}):
            for scale in (.75,1.,1.25):
                sd=sig['mae' if key=='mae' else 'rank']*scale
                for level in (.95,.975):
                    tc=t.ppf((1+level)/2,n-1)
                    for theta in sorted({margin,margin+step,margin+2*step,0. if key=='rank_noninferiority' else margin+4*step}):
                        power=nct.sf(tc,n-1,(theta-margin)/(sd/n**.5))
                        records.append(dict(claim=claim,n_independent_replay_bundles=n,planning_sd=sd,sd_multiplier=scale,
                            assumed_true_gain=theta,lower_bound_margin=margin,level=level,
                            expected_halfwidth_using_planning_sd=tc*sd/n**.5,probability_lower_bound_clears_margin=power))
    table(records,out)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('lock',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args(); operating_characteristics(a.lock,a.out)

if __name__=='__main__':
    main()
