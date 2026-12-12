"""Finite leader decisions, radius endpoints and the signed MT count comparison."""
from collections import Counter


def overtake_candidates(row):
    return [r for r in [*row['arms'].values(),*row['adaptive']] if r['status']=='strict_overtake']


def budget_decision(rows):
    tags = Counter()
    arms = Counter()
    protected, strict, joint = 0,0,0
    split = {'direct_rich':Counter(),'other':Counter()}
    for r in rows:
        confirmed = bool(overtake_candidates(r))
        known = r['certified_non_overtake']
        neg, strict_ = known,r['certified_strict_lead']
        glob = r['bounds']['global'] < 0.
        local = r['bounds']['local_norm'] is not None and r['bounds']['local_norm'] < 0.
        direc = r['bounds']['local_directional'] is not None and r['bounds']['local_directional'] < 0.
        direct_only = bool(r['arms']['direct'].get('direct_non_overtake',False))
        clean = r['arms']['clean']['status']=='strict_overtake'
        profile = r['arms']['profile']['status']=='strict_overtake'
        direct = r['arms']['direct']['status']=='strict_overtake'
        exact_tie = any(a['status'].startswith('exact_') for a in [*r['arms'].values(),*r['adaptive']])
        assert not (neg and confirmed) and not (strict_ and exact_tie)
        tags.update({
            'challengers':1,'confirmed_overtake':confirmed,'certified_non_overtake':neg,
            'certified_strict_lead':strict_,'exact_tie_witness':exact_tie,
            'certifiers_only_resolved':neg,'witnesses_only_resolved':confirmed,
            'combined_resolved':neg or confirmed,'unresolved':not (neg or confirmed),
            'global':glob,'norm':local,'directional':direc,'added_norm_after_global':not glob and local,
            'added_directional_after_global_and_norm':not glob and not local and direc,
            'direct_only_cannot_overtake':direct_only,
            'outside_direct_edge_necessary_at_cap':direct_only and confirmed,
            'clean_only_vs_profile':clean and not profile,'profile_only_vs_clean':profile and not clean,
            'both_clean_profile':clean and profile,
            'clean_profile_same_candidate':r['arms']['clean'].get('edit_ids_sha256')==r['arms']['profile'].get('edit_ids_sha256'),
        })
        protected += neg
        strict += strict_
        joint += neg or confirmed
        for a, rec in r['arms'].items():
            arms.update({a+'_attempted_refits':rec['refits'],a+'_crossings':rec['status']=='strict_overtake',
                         a+'_failed': rec['status'] in ('fit_failed','candidate_unavailable')})
        arms.update({'adaptive_attempted_refits':len(r['adaptive']),
                     'adaptive_crossings':any(a['status']=='strict_overtake' for a in r['adaptive'])})
        split['direct_rich' if r['direct_rich'] else 'other'].update(dict(challengers=1,global_certificate=glob,
            certified=neg, clean=clean, profile=profile, direct=direct, adaptive=confirmed and not(clean or profile or direct),
            resolved=neg or confirmed, same_candidate=r['arms']['clean'].get('edit_ids_sha256')==r['arms']['profile'].get('edit_ids_sha256')))
    all_protected = bool(rows) and protected==len(rows)
    any_witness = bool(tags['confirmed_overtake'])
    any_tie = bool(tags['exact_tie_witness'])
    return dict(adjudication=('confirmed_exposure' if any_witness else ('confirmed_non_overtake' if all_protected else
                ('unresolved' if rows else 'baseline_ambiguous'))),
                preserves_unique_lead=('no' if any_witness or any_tie else ('yes' if rows and strict==len(rows) else 'unresolved')),
                all_challengers_certified=all_protected,any_witness=any_witness,
                coverage={k:int(v) for k,v in tags.items()}, arms={k:int(v) for k,v in arms.items()},
                by_direct_support={k:{g:int(n) for g,n in v.items()} for k,v in split.items()})


def radius(grid):
    """Grid maps cap -> all target rows. Endpoints are inclusive edit counts."""
    if not grid or not any(grid.values()):
        return dict(L=None,U=None,U_unbounded=False,status='baseline_ambiguous')
    decisions = {m:budget_decision(rows) for m,rows in grid.items()}
    ll = max((m for m,res in decisions.items() if res['all_challengers_certified']),default=0)
    witness = min(((a['spent'],m,r['target'][1],a['arm'],a['edit_ids_sha256']) for m, rows in grid.items() for r in rows
                   for a in overtake_candidates(r)),default=None)
    lo = {}
    for m,rows in grid.items():
        for r in rows:
            if r['certified_non_overtake']:
                j = r['target'][1]
                lo[j] = max(lo.get(j,1),m+1)
    js = sorted(r['target'][1] for r in next(rows for rows in grid.values() if rows))
    l_by_challenger = {j:lo.get(j,1) for j in js}
    least = min(l_by_challenger.values())
    # Monotonic transfer: certificates at distinct offered caps can be reused
    # at any smaller cap. The min over target-specific maxima is a sound bound.
    l = max(ll+1,least)
    assert l==least and (witness is None or l<=witness[0]), (l,witness)
    return dict(L=l,U=None if witness is None else witness[0],U_unbounded=witness is None,
                status='open' if witness is None else ('exact' if l==witness[0] else 'bracketed'),
                best_witness=None if witness is None else dict(spent=witness[0], cap=witness[1],
                    challenger=witness[2],arm=witness[3],edit_ids_sha256=witness[4]),
                certified_through=l-1, least_certified_challengers=[j for j in js if l_by_challenger[j]==least],
                lower_by_challenger=l_by_challenger,
                source_of_lower='max_certified_by_target_then_min' if l>ll+1 else ('guarded_baseline' if l==1 else 'common_certified_cap'))


def mt_difference(h,g,N):
    K = N//200
    if h['L'] is None or g['L'] is None:
        return dict(N=N,K=K,one_cell=1/N,status='undefined',lower=None,upper=None,
                    lower_unbounded=False,upper_unbounded=False)
    low = h['L']-g['U'] if g['U'] is not None else None
    high = h['U']-g['L'] if h['U'] is not None else None
    if low is not None and low>K:
        verdict = 'human_larger'
    elif high is not None and high<-K:
        verdict = 'gpt4_larger'
    elif low is not None and high is not None and low>=-K and high<=K:
        verdict = 'bounded_small_difference'
    else:
        verdict = 'unresolved'
    return dict(N=N,K=K,one_cell=1/N,status=verdict,lower=low,upper=high,
                lower_unbounded=low is None,upper_unbounded=high is None)


def next_mt_query(h,g,N,done_h,done_g,ceil_div=10):
    caps = min(N,N//ceil_div)
    ends = (h,g)
    done = (set(done_h),set(done_g))
    K = N//200
    proposals = []
    allowed = []
    for k,(end,other,visited) in enumerate(zip(ends,ends[::-1],done,strict=True)):
        lo = end['L']
        hi = min(caps,end['U']-1) if end['U'] is not None else caps
        if lo is None or lo>hi:
            allowed.append([])
            continue
        segments = []
        for v in sorted(m for m in visited if lo<=m<=hi) + [hi+1]:
            if v>lo:
                segments.append((lo,v-1))
            lo = v+1
        allowed.append(segments)
        if other['U'] is not None:
            m = other['U']+K
            if any(a<=m<=b for a,b in segments):
                proposals.append((m,k))
    if proposals:
        m,k = min(proposals)
        return k,m,'materiality_boundary'
    options = [(-(b-a+1),k,a,b) for k,segments in enumerate(allowed) for a,b in segments]
    if options:
        _,k,a,b = min(options)
        return k,(a+b)//2,'widest_unqueried_band_midpoint'
    return None