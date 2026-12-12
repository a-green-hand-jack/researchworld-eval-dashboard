"""Endpoint extraction on recorded correct counts, not rounded percentages."""
from engine import CADENCE, METRIC_INDEX as IX, NCONF, threshold

RULES = {'primary': (99, 95, 10), 'looser': (98, 90, 10), 'stricter': (100, 99, 10),
         'cadence20': (99, 95, 20)}


def confirmations(rows, col, n, pct, start=0):
    streak = 0
    for r in rows:
        t = r[0]
        if t < start:
            continue
        streak = streak+1 if threshold(r[col], n, pct) else 0
        if streak >= NCONF:
            return t
    return None


def one_case(path, horizon, rule='primary', *, post_gate=False, fit_only=False):
    ft, gt, cadence = RULES[rule]
    rows = [r for r in path['rows'] if r[0] <= horizon and r[0] % cadence == 0]
    nt, nh = path['train_n'], path['held_n']
    start = cadence if post_gate else 0
    T_F = confirmations(rows, IX['train_correct'], nt, ft, start)
    T_G = None if fit_only else confirmations(rows, IX['held_correct'], nh, gt, start)
    last = path['last_valid_update']
    fail = path['first_nonfinite_evaluation']
    # Failure exactly at H omits the cap checkpoint: time bounds can still coincide while event status is missing.
    full = last is not None and last >= horizon
    failed = fail is not None and fail <= horizon
    assert full or failed, 'path was not followed to fixed horizon and has no recorded failure'
    first_missing = min(horizon, (last//cadence+1)*cadence) if last is not None else 0
    def bracket(t):
        return (t, t) if t is not None else (horizon if full else first_missing, horizon)
    Flo, Fhi = bracket(T_F)
    Glo, Ghi = (None, None) if fit_only else bracket(T_G)
    frow = next((r for r in rows if r[0] == T_F), None)
    at_fit = None if frow is None or fit_only else frow[IX['held_correct']]/nh
    both = T_F is not None and T_G is not None
    if fit_only:
        state, completed, absolute = 'fit' if T_F is not None else 'not_fit', None, None
    elif both:
        absolute = int(at_fit < .5 and T_G-T_F >= 200)
        completed = int(at_fit < .5 and T_G-T_F >= max(200, 2*T_F))
        state = 'completed_delay' if completed else 'both_without_delay'
    elif not full:
        state = 'incomplete_followup'
        # A held-out event without fit in this prefix cannot have a preceding fit later.
        completed = absolute = 0 if T_G is not None or (at_fit is not None and at_fit >= .5) else None
    else:
        completed = absolute = 0
        state = 'fit_only' if T_F is not None else 'held_only' if T_G is not None else 'neither'
    if failed:
        state = 'failure'
    t50 = None if fit_only else confirmations(rows, IX['held_correct'], nh, 50, start)
    def n_reverse(t, col, n, pct):
        return sum(r[0] > t and not threshold(r[col], n, pct) for r in rows) if t is not None else None
    def terminal(metric, denom=1):
        return rows[-1][IX[metric]]/denom if rows and denom and rows[-1][IX[metric]] is not None else None
    assert Flo <= Fhi and (fit_only or Glo <= Ghi)
    return {'horizon': horizon, 'rule': rule, 'train_n': nt, 'held_n': nh, 'T_F': T_F, 'T_G': T_G,
            'event_F': int(T_F is not None), 'event_G': None if fit_only else int(T_G is not None),
            'full_followup': int(full), 'first_nonfinite_evaluation': fail if failed else None,
            'last_valid_update': min(last, horizon) if last is not None else None,
            'F': Flo if Flo == Fhi else None, 'G': Glo if Glo == Ghi else None,
            'D': Glo-Flo if Glo is not None and Glo == Ghi and Flo == Fhi else None,
            'F_lo': Flo, 'F_hi': Fhi, 'G_lo': Glo, 'G_hi': Ghi,
            'state': state, 'completed': completed, 'completed_absolute': absolute,
            'held_at_fit': at_fit, 'T_50': t50, 'rise_50_to_G': T_G-t50 if T_G is not None and t50 is not None else None,
            'fit_reversal_checkpoints': n_reverse(T_F, IX['train_correct'], nt, ft),
            'held_reversal_checkpoints': None if fit_only else n_reverse(T_G, IX['held_correct'], nh, gt),
            'final_train_accuracy': terminal('train_correct', nt), 'final_held_accuracy': terminal('held_correct', nh),
            'final_train_loss': terminal('train_loss'), 'final_held_loss': terminal('held_loss'),
            'final_held_margin': terminal('held_margin'),
            'parameters': path['model_parameters'], 'cpu_seconds': path['cpu_seconds'], 'wall_seconds': path['wall_seconds'],
            **{f'{s}_n': n for s, n in path['strata_n'].items()},
            **{f'final_{s}_accuracy': terminal(f'{s}_correct', n) for s, n in path['strata_n'].items()},
            **{f'final_{s}_loss': terminal(f'{s}_loss') for s in path['strata_n']}}


def activity(treated, sham_case):
    end = sham_case['T_G'] if sham_case['T_G'] is not None else sham_case['horizon']
    before = [r for r in treated['rows'] if r[0] <= end and r[IX['logit_ratio']] is not None]
    last = before[-1] if before else None
    def value(column):
        return last[IX[column]] if last is not None else None
    return {'activity_through': end, 'activity_last_checkpoint': last[0] if last else None,
            'activity_05': int(any(r[IX['logit_ratio']] >= .05 for r in before)),
            'maximum_logit_ratio_through': max((r[IX['logit_ratio']] for r in before), default=None),
            'inp_move_at_activity_followup': value('inp_move'), 'out_norm_at_activity_followup': value('out_norm'),
            'abl_held_loss_at_activity_followup': value('abl_held_loss'), 'held_loss_at_activity_followup': value('held_loss'),
            'abl_train_loss_at_activity_followup': value('abl_train_loss'), 'train_loss_at_activity_followup': value('train_loss')}
