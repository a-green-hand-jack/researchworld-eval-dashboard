"""Lower certificates, refitted witness baselines, and cap-aware exact checks."""
import math
from time import perf_counter

import numpy as np

from .model import sign


def required_reduction(threshold, direct, single):
    """Minimum k for 2*direct + 1*single reductions to exceed threshold."""
    # Argument is an exact integer or half-integer (all ties have half credit).
    if 2*direct+single <= threshold:
        return None
    if 2*direct > threshold:
        return max(0, math.floor(threshold/2)+1)
    return direct + math.floor(threshold-2*direct)+1


def prefix(capacity, types, k):
    out = np.zeros_like(capacity)
    for i in types:
        if k == 0:
            break
        out[i] = min(k,capacity[i])
        k -= out[i]
    assert k == 0
    return out


def grid(lower, maximum, dense):
    if lower > maximum:
        return []
    lower = max(1, lower)
    ks = list(range(lower, min(maximum,lower+dense-1)+1))
    while ks[-1] < maximum:
        ks.append(min(maximum, max(ks[-1]+1,math.ceil(1.25*ks[-1]))))
    return ks[:2*dense-1]+[maximum] if len(ks)>2*dense else ks


def case_audit(model, fit, edits, i, j, *, exact_cap=512, adaptive_cap=192, dense=128,
               calibration_steps=3):
    """Case named i,j (canonical); certificate oriented by fitted order, never lexical for ties."""
    started = perf_counter()
    named_sign = sign(fit,i,j)
    ga = float(fit.scores[i]-fit.scores[j])
    a,b = (j,i) if ga < 0 else (i,j)
    o = dict(model_i=model.names[i],model_j=model.names[j],named_order=named_sign,
             upper_model=model.names[a],lower_model=model.names[b],
             score_gap_named=ga, gap=abs(ga), gap_error=fit.gap_error,
             baseline_residual=fit.residual, fit_rows=model.N, editable_rows=edits.M,
             ridge=model.ridge)
    if named_sign in ('boundary','fit_failed'):
        return dict(o, stratum='baseline_unresolved', L=None, U=None,
                    resolution='baseline_unresolved', seconds=perf_counter()-started)

    g = abs(ga)
    tied = model.refit(start=fit.scores,tie=(a,b))
    q,qe = tied.q,tied.q_error
    qlo = max(0., q-qe) if tied.converged else 0.
    lq = math.floor(qlo)+1
    lr = math.floor(max(0.,g-fit.gap_error)*model.ridge/2)+1
    v,rloc = model.local_voltage(fit,a,b)
    impact = v[edits.winner]-v[edits.loser]
    c = np.zeros(model.m, dtype=int)
    c[a],c[b] = 1,-1
    red = c[edits.winner]-c[edits.loser]
    d = model.pair[a]-model.pair[b]
    d[[a,b]] = 0
    dm,dp = int(d[d<0].sum()),int(d[d>0].sum())
    twins = not np.any(d)
    t = float(model.raw_wins[a]-model.raw_wins[b])
    cap = edits.capacity
    D = int(cap[red==2].sum())
    S = int(cap[red==1].sum())
    direct_types = edits.ids[red[edits.ids]==2]
    lcount = required_reduction(t-dp, D, S)
    ucount = required_reduction(t-dm, D, S)
    good = edits.ids[(edits.winner[edits.ids]!=b)&(edits.loser[edits.ids]!=a)]
    # Explicitly protect the proven direct-first ordering from float ordering noise.
    types = good[np.lexsort((good,-impact[good],-(red[good]==2).astype(int)))]
    max_k = int(cap[types].sum())
    lower = None if lcount is None else max(1,lq,lr,lcount)
    impossible = lower is None or lower > max_k
    analytic = None if impossible else lower
    stratum = 'direct_capacity' if D>=lq else 'schedule_twins' if twins else 'hard'
    o.update(stratum=stratum, twins=twins, D=D, S=S, max_nonworsening=max_k,
             L_ridge=lr,L_q=lq,L_count=lcount,L_analytic=analytic,
             q=q,q_error=qe,q_fit_ok=tied.converged,q_residual=tied.residual,q_iterations=tied.iterations,
             local_resistance=rloc,local_newton=g/rloc,path_conductance=q/g,
             third_schedule_negative=dm,third_schedule_positive=dp,win_total_gap=t,
             a_participation=int(model.pair[a].sum()),b_participation=int(model.pair[b].sum()),
             head_to_head=int(model.pair[a,b]))

    # cache holds validated refits, never linearized scores. Per-method counters
    # distinguish conceptual candidate evaluations from new solver work.
    cache = {}
    total_refits = 0
    methods = {}
    winner = None
    upper = None
    joined_trace = []

    def new_method(name, cap=None):
        methods[name] = dict(tested=0, refits=0, reused=0, failed=0, boundary=0,
                             U=None, status='no_verified_witness', cap=cap,
                             max_tested_k=None, witness=None, seconds=0.)

    def check(profile, method, start=None):
        nonlocal upper,winner,total_refits
        timer = perf_counter()
        stats = methods[method]
        assert np.all(profile>=0) and np.all(profile<=cap)
        key = profile.tobytes()
        kk = int(profile.sum())
        stats['tested'] += 1
        stats['max_tested_k'] = max(stats['max_tested_k'] or 0,kk)
        if key in cache:
            f, pos = cache[key]
            stats['reused'] += 1
        else:
            f = model.refit(edits.outcome(model,profile),start=fit.scores if start is None else start)
            pos = sign(f,a,b)
            # For schedule twins the exact fractional-win identity detects true ties.
            if pos == 'boundary' and twins and t-int(np.dot(red,profile))==0:
                pos = 'tie_exact'
            cache[key] = (f,pos)
            stats['refits'] += 1
            total_refits += 1
        if pos == 'negative':
            witness = dict(k=kk, gap=float(f.scores[a]-f.scores[b]), residual=f.residual,
                           gap_error=f.gap_error, iterations=f.iterations,
                           types=edits.provenance(model,profile))
            if stats['U'] is None or kk < stats['U']:
                stats['U'],stats['witness'] = kk,witness
            stats['status'] = 'witness'
            if upper is None or kk < upper:
                upper, winner = kk, method
        if pos == 'boundary':
            stats['boundary'] += 1
        if pos == 'tie_exact':
            stats['boundary'] += 1
        if pos in ('tie_exact','boundary'):
            joined_trace.append(dict(method=method,k=kk,sign=pos,gap=float(f.scores[a]-f.scores[b]),
                                     gap_error=f.gap_error,residual=f.residual,
                                     types=edits.provenance(model,profile)))
        if pos == 'fit_failed':
            stats['failed'] += 1
        stats['seconds'] += perf_counter()-timer
        return f,pos

    new_method('direct',4)
    if D:
        guess = math.floor(q)+1 if tied.converged else 1
        test = sorted({k for k in (guess-1,guess,guess+1,min(D,lq)) if 0 < k <= D})
        for k in test:
            _, pos = check(prefix(cap,direct_types,k),'direct')
            if pos == 'negative':
                break
        if methods['direct']['U'] is None and D not in test and len(test)<4:
            check(prefix(cap,direct_types,D),'direct')
    else:
        methods['direct']['status'] = 'no_direct_capacity'

    new_method('count',1)
    if ucount is not None:
        candidate = edits.ids[red[edits.ids]>0]
        candidate = candidate[np.argsort(-red[candidate],kind='stable')]
        check(prefix(cap,candidate,ucount),'count')
    else:
        methods['count']['status'] = 'no_sufficient_count_candidate'

    new_method('static',2*dense)
    if not impossible:
        for k in grid(analytic,max_k,dense):
            _, pos = check(prefix(cap,types,k),'static')
            if pos == 'negative':
                break
    else:
        methods['static']['status'] = 'certified_unreachable'

    new_method('adaptive',adaptive_cap)
    if stratum == 'hard' and not impossible:
        profile = prefix(cap,direct_types,D)
        ff = fit
        if D:
            ff,_ = check(profile,'adaptive')
        used = int(profile.sum())
        # Evaluate each adaptive update to recompute its derivative, even below L.
        while methods['adaptive']['tested'] < adaptive_cap and used < max_k and ff.converged:
            vv,_ = model.local_voltage(ff,a,b)
            im = vv[edits.winner]-vv[edits.loser]
            available = types[cap[types]>profile[types]]
            ix = available[np.argmax(im[available])]
            profile[ix] += 1
            used += 1
            ff,pos = check(profile,'adaptive',start=ff.scores)
            if pos == 'negative':
                break
        z = methods['adaptive']
        if z['U'] is None and z['tested'] >= adaptive_cap and used < max_k:
            z['status'] = 'cap'
    else:
        methods['adaptive']['status'] = 'not_hard' if stratum!='hard' else 'certified_unreachable'

    original_upper = upper
    exact_stats = []
    new_method('exact',exact_cap)
    if impossible:
        methods['exact']['status'] = 'certified_unreachable'
    elif upper == lower:
        methods['exact']['status'] = 'bracket_already_exact'
    elif not exact_cap:
        methods['exact']['status'] = 'disabled'
    else:
        # Any minimum across <=k edits uses every beneficial direct reversal if k>D.
        # All uniformly worsening types are excluded. Search the remaining
        # multiset tree up to k-D; monotonicity is used only for the optimum.
        other = types[red[types]!=2]
        seen = set()
        fit_bound = {}
        for k in range(lower,min(max_k,lower+calibration_steps-1)+1):
            if upper is not None and upper <= k:
                break
            ss = dict(k=k, forced_direct=min(k,D), new_profiles=0, visited=0, bound_refits=0,
                      pruned_q=0, pruned_count=0, boundaries=0, failures=0, status=None)
            exact_stats.append(ss)
            root = prefix(cap,direct_types,min(k,D))
            residual = max(0,k-D)
            undecided = False

            def visit(used, start):
                nonlocal undecided
                prof = root.copy()
                if used:
                    np.add.at(prof, np.asarray(used,dtype=int), 1)
                key = prof.tobytes()
                if key not in seen:
                    if len(seen) >= exact_cap:
                        return 'cap'
                    seen.add(key)
                    ss['new_profiles'] += 1
                ss['visited'] += 1
                rem = residual-len(used)
                delta = t-int(np.dot(red,prof))
                # Upper bound on the reduction possible even with full remaining type support.
                left = other[start:]
                inc = int((cap[left]-prof[left])[red[left]==1].sum())
                if delta - min(rem,inc) >= dp:
                    ss['pruned_count'] += 1
                    return None
                ff, pos = check(prof,'exact')
                if pos == 'negative':
                    return 'witness'
                if pos in ('boundary','fit_failed'):
                    ss['boundaries'] += pos=='boundary'
                    ss['failures'] += pos=='fit_failed'
                    undecided = True
                if rem <= 0:
                    return None
                if pos=='positive' and rem>0:
                    if key not in fit_bound:
                        fq = model.refit(edits.outcome(model,prof),start=tied.scores,tie=(a,b))
                        fit_bound[key] = fq.q-fq.q_error if fq.converged else -math.inf
                        ss['bound_refits'] += 1
                    if fit_bound[key] >= rem:
                        ss['pruned_q'] += 1
                        return None
                for ix in range(start,len(other)):
                    tp = other[ix]
                    if prof[tp] < cap[tp]:
                        ans = visit(used+(int(tp),),ix)
                        if ans:
                            return ans
                return None

            outcome = visit((),0)
            if outcome:
                ss['status'] = outcome
                break
            if undecided:
                ss['status'] = 'numeric_boundary'
                break
            ss['status'] = 'no_crossing'
            lower = k+1
        if exact_stats:
            methods['exact']['status'] = exact_stats[-1]['status']
        else:
            methods['exact']['status'] = 'bracket_already_exact'
        impossible |= lower > max_k

    if impossible and upper is not None or upper is not None and lower is not None and upper < lower:
        raise AssertionError((o,lower,upper,winner,methods,exact_stats))
    if impossible:
        resolution = 'unreachable'
    elif upper is None:
        resolution = 'open'
    elif upper > lower:
        resolution = 'interval'
    else:
        resolution = 'exact_direct' if methods['direct']['U']==upper and analytic==lower else (
            'exact_twins' if twins and lcount==lower and methods['count']['U']==upper else (
            'exact_calibrated' if lower!=analytic else 'exact_bracket'))
    return dict(o, L=None if impossible else lower, U=upper, U_precalibration=original_upper,
                resolution=resolution, bound_unreachable_analytic=analytic is None,
                best_method=winner, audit_refits=total_refits,
                audit_tiebound_refits=1+sum(ss['bound_refits'] for ss in exact_stats),
                methods=methods, calibration=exact_stats, boundary_profiles=joined_trace,
                seconds=perf_counter()-started)


def state(lo,hi,resolution,k):
    if resolution == 'baseline_unresolved':
        return 'baseline_unresolved'
    if hi is not None and hi <= k:
        return 'witnessed_possible'
    if resolution == 'unreachable' or lo is not None and lo > k:
        return 'certified_impossible'
    return 'unresolved'
