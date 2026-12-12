"""Label fixed-fit matched bounds and audit materiality without new draws."""
import argparse
import json
from pathlib import Path
from .common import write_json

ESTIMAND = {
    'central_point_estimates': 'deterministic central cutoff, coverage validated within tolerance',
    'bounds_when_certified': 'expected size at exact target coverage by mixing nested anchor sets',
    'mixture': 'one weight for the marginal obligation; separate weights in the two groups for the group obligation',
    'mixture_weights_estimated_or_randomization_implemented': False,
    'shared_cutoff_status': 'deterministic common cutoff, not arbitrary randomization or attainment of coverage floors',
}


def annotate(result):
    """Add explicit plug-in and conservative materiality gates to a fixed-fit result.

    The scale is five percent of the true group oracle's volume. A simultaneous
    lower bound for that volume gives a sufficient symmetric equivalence band.
    Failure under the smaller band does not prove practical nonequivalence.
    """
    group_oracle, = [r for r in result['matches'] if r['score']=='oracle_raw' and r['obligation']=='group']
    plugin=.05*group_oracle['volume'][0]
    lower=.05*max(0.,group_oracle['volume_exact_target_bounds'][0])
    assert abs(result['material_volume_margin']-plugin)<1e-15
    oracle_valid=group_oracle['status']=='validated'
    result.update(coverage_estimand=ESTIMAND,material_volume_margin_plugin=plugin,
                  material_volume_margin_conservative=lower if oracle_valid else None)
    for r in result['contrasts']:
        lo,hi=r['interval']; valid=r['match_status']=='validated'
        in_plugin=bool(valid and lo>=-plugin and hi<=plugin)
        in_lower=bool(valid and oracle_valid and lo>=-lower and hi<=lower)
        assert r['within_material_band']==in_plugin
        r.update(within_material_band_plugin=in_plugin,within_material_band_conservative=in_lower)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folders',type=Path,nargs='+'); a=p.parse_args()
    for folder in a.folders:
        cells=[]
        for f in sorted(folder.glob('d*.json')):
            result=annotate(json.loads(f.read_text()))
            write_json(f,result)
            cells.extend(result['contrasts'])
        print(f'{folder}: {len(cells)} contrasts; plug-in={sum(r["within_material_band_plugin"] for r in cells)}; '
              f'conservative={sum(r["within_material_band_conservative"] for r in cells)}')


if __name__=='__main__':
    main()
