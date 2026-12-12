#!/usr/bin/env python3
"""Generate proposal-only audit manifests and simulate anchor-rule resolution.

No study data are opened. Sample sizes and CPU costs are design forecasts;
only simulation trial/pass counts and exact binomial operating characteristics
are computed. The production split and timing must come from the analysis owner.
"""
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta, binom

OUT = Path(__file__).resolve().parent
P = [("GC", "LR", 200), ("GC", "GBT", 200), ("ACS", "LR", 400),
     ("ACS", "GBT", 400), ("ACS", "MLP", 400), ("PD", "LR", 150),
     ("PD", "GBT", 150), ("PD", "MLP", 150)]
BUDGETS = (64, 128, 512)
TRIALS = 50_000
SEED = 14651103

def emit(name, record):
    (OUT / name).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def cell_id(d, m, q):
    return f"{d}_{m}_Q{q:03}"


fixed = "case IDs, fitted model and preprocessing, finite background, score, original player order, endpoints; independent RNG for different calls"
unit = "one held-out independent row/household group, conditional on benchmark fit and background"
miss = "keep all eligible cases; invalid approximate output is failure to deliver; bracket valid approximate outputs with missing oracle and report reason-coded coverage"
contrasts = [
    dict(id="C-ONE", kind="effect", target="each protected benchmark predictor, preselected middle cap",
         estimand="single execution joint adequacy probability minus 0.90",
         unit=unit, endpoint="signed top-three exact set plus E <= 0.10, probability difference",
         intervention="replace oracle output with one fresh independent M_KERNEL execution at Q128",
         held_fixed=fixed, margin=0.05,
         falsifier="simultaneous upper endpoint below 0.90 on a protected cell rules out sufficiency there",
         decision_rule="r=0 anchor CP interval with Bonferroni correction for eight cells; lower bound >=0.90 suffices, upper <0.90 insufficient, otherwise unresolved; all-repeat rates complementary",
         failure_policy=miss),
    dict(id="C-AGREE", kind="effect", target="ran twice independently at same cap on held-out cases",
         estimand="probability that two valid identical signed displays are wrong conditional on agreement, minus 0.10; also show unconditional wrong agreement and agreement coverage",
         unit=unit, endpoint="same signed set and wrong relative to exact, probability difference",
         intervention="repeat exact same fixed-background estimator with a fresh explainer seed",
         held_fixed=fixed, margin=0.05,
         falsifier="lower bound of conditional common-wrong rate above 0.10 refutes reliable corroboration in measured cell",
         decision_rule="ratio of all-pairs case-group means descriptively; fixed (r0,r1) pair at M_KERNEL Q128 for CP family over five nonlinear cells (per-tail .005); low if >=51 agreeing groups and upper <=.10, high if lower >.10, otherwise unresolved",
         failure_policy="two valid outputs needed for agreement; retain all agreeing cases in denominator; CP lower from known wrong, upper from known wrong or unknown; no conditional estimate at zero agreement"),
    dict(id="C-RELEASE", kind="effect", target="secondary same-total-cap release policies on the five nonlinear panels with M_KERNEL",
         estimand="gate minus single-run probability of any release, joint-pass release and joint-fail release, per eligible group",
         unit=unit, endpoint="release coverage and joint fidelity on common eligible denominator; cost measured separately",
         intervention="Q064 r0,r1 release first valid vector on signed agreement vs releasing valid Q128 r0 vector unconditionally",
         held_fixed=fixed, margin=0.05,
         falsifier="lower conditional release risk with severe loss of passing releases does not establish dominance",
         decision_rule="report all paired deltas and their descriptive uncertainty; no claim of equal actual cost or superior policy from conditional risk alone",
         failure_policy="withheld cases are not wrong releases; report released-and-truth-unknown separately and bracket; whole eligible denominator"),
    dict(id="C-GAP", kind="effect", target="descriptive contrast of fragile vs separated reference reasons in nonlinear models, same cap",
         estimand="signed-set failure probability rho<=0.025 minus probability rho>0.10",
         unit=unit, endpoint="signed-set failure probability difference", intervention="none, prespecified exact reference margin stratification, not a causal treatment",
         held_fixed=fixed, margin=0.10,
         falsifier="upper bound below +0.10 rules out the practically meaningful difference for the measured cell",
         decision_rule="stratified case interval; lower >0.10 supports meaningful separation, upper <0.10 evidence against, else unresolved",
         failure_policy=miss+"; retain intermediate and thin strata in the full curve"),
    dict(id="C-METHOD", kind="effect", target="all protected shared benchmark cells",
         estimand="joint success probability for M_LEV or M_PERM minus M_KERNEL, with seconds and exercised model rows reported separately",
         unit=unit, endpoint="paired signed difference of all-eligible one-shot joint success rates",
         intervention="swap coalition design/solver under the same finite game and same cap",
         held_fixed=fixed, margin=0.05,
         falsifier="paired intervals excluding a practical competitor gain; convergence, crossovers and reversals retained",
         decision_rule="paired case interval comparing rate differences to +/-0.05; pointwise unless adjusted; no winner claim from pooled sign alone",
         failure_policy=miss),
]
emit("study_plan.json", dict(revision="idea-v1-preconfirmatory", phase="pilot",
     split_unit="case group (ACS household; exact input fingerprint groups for GC/PD)",
     splits=dict(pilot=[], evaluation=[]), contrasts=contrasts,
     status="No IDs materialized; proposal phase is deliberately not locked. See protocol.md."))

methods = [
    dict(id="M_KERNEL", role="focal", variant="optimized upstream KernelSHAP without support truncation, exact-invariance adapter unless parity-verified unchanged", source="methods.md: shap v0.47.2 _kernel.py; Lundberg and Lee (2017)"),
    dict(id="M_LEV", role="competitive", variant="fixed-count complemented paired Leverage SHAP", source="methods.md: authors' released source at 9702c2cc6386e13fca20b9caeb8747dedf253cef; Musco and Witter (ICLR 2025)"),
    dict(id="M_PERM", role="competitive", variant="upstream antithetic permutation, exact-invariance masker unless parity-verified unchanged", source="methods.md: shap v0.47.2 _permutation.py, _tabular.py"),
    dict(id="M_EXACT", role="oracle", variant="exact finite-game reference with model-specific validation", source="protocol.md: exhaustive subset, grouped LR closed form, or raw output interventional TreeSHAP"),
    dict(id="M_K10", role="isolation", variant="secondary support-truncation sensitivity", source="methods.md: shap v0.47.2 _kernel.py, l1_reg=num_features(10)"),
]
pa = dict(id="C-METHOD", mode="practical", status="active", focal="M_KERNEL", references=["M_LEV", "M_PERM"], cells=[cell_id(d, m, q) for d, m, _ in P for q in BUDGETS])
so = dict(id="C-METHOD-K10", mode="component", status="active", focal="M_KERNEL", references=["M_K10"], cells=["GC_GBT_Q128"])
runs = [dict(claim=c["id"], cell=cell, method=method, status="planned",
             panel_id=cell.split("_")[0]+"_HOLDOUT", evaluator_id="EXACT_SIGNED_TOP3_LINF",
             budget_id=cell.rsplit("_",1)[-1], intended_contract="design/protocol.md")
        for c in [pa, so] for cell in c["cells"] for method in [c["focal"], *c["references"]]]
emit("baseline_matrix.json", dict(methods=methods, claims=[pa, so], runs=runs,
     status="Design proposal: planned means no implemented/configured/raw-row match verified; plan checker is expected to flag these rows.",
     oracle_panels=[f"{d}_{m}" for d,m,_ in P],
     linked_estimands={"C-METHOD-K10": "Secondary support truncation contrast under C-METHOD, not a production priority ahead of the main peers"},
     derived_contrasts={"C-RELEASE": "Reuses M_KERNEL Q064 and Q128 runs on the same five nonlinear panels; report policy comparisons and actual totals separately"}))

rng = np.random.default_rng(SEED)
alpha_tail = 0.05 / (2 * len(P))

def bn_rule(n):
    high = next(k for k in range(n+1) if binom.sf(k-1,n,.90) <= alpha_tail)
    low = max(k for k in range(n+1) if binom.cdf(k,n,.90) < alpha_tail)
    return low, high

scenarios = [("boundary_any_error", "null", .90, "either"),
             ("strong_adequate", "alternative", .98, "above"),
             ("strong_insufficient", "alternative", .78, "below")]

def get_scenarios(n):
    low, high = bn_rule(n)
    rows = []
    for sid, kind, p, direction in scenarios:
        draws = rng.binomial(n, p, size=TRIALS)
        if direction == "either":
            selected = (draws <= low) | (draws >= high)
        elif direction == "above":
            selected = draws >= high
        else:
            selected = draws <= low
        rows.append(dict(id=sid, kind=kind, trials=TRIALS, passes=int(selected.sum()), p=p, decisive_direction=direction))
    return rows

def bounds(n):
    low, high = bn_rule(n)
    return {"n": n, "call_insufficient_at_most": low, "call_sufficient_at_least": high,
            "conditional_probabilities": {str(p): {"insufficient": float(binom.cdf(low,n,p)),
                                                   "sufficient": float(binom.sf(high-1,n,p))}
                                          for p in (.78,.85,.90,.95,.98)}}

# These are CPU-time allowances per case across R=16 runs and all three peers at a cap;
# not measurements. Rebuild after development timings. Exact reuses its result over caps.
costs = {"LR": (1.7,2.7,7.0), "MLP": (2.0,4.0,9.0), "GBT": (2.5,5.5,16.0)}
control = dict(id="CONTROL_FIXTURES", role="control", independent_unit="constructed fixture, not population inference",
               outer_units=5, cpu_seconds_per_unit=30.0, parallel_jobs=1, threads_per_job=1, peak_gib_per_job=1,
               stages=[dict(name="planned_fixtures", input_units=5, min_units=5)])
cells = [control]
for d,m,n in P:
    for k,q in enumerate(BUDGETS):
        c = dict(id=cell_id(d,m,q), role="decisive" if q==128 else "stress", independent_unit=unit,
                 outer_units=n, cpu_seconds_per_unit=costs[m][k], parallel_jobs=4, threads_per_job=1, peak_gib_per_job=1.5,
                 stages=[dict(name="planned_background_rows", input_units=16, min_units=16),
                         dict(name="planned_groups", input_units=n, min_units=140)])
        if q==128:
            c.update(size_cap=.01, power_floor=.80, scenarios=get_scenarios(n))
        cells.append(c)
regime = dict(cpu_hours_cap=24.0, fixed_cpu_hours=2.0, reserve_cpu_hours=5.0,
              ram_gib_cap=12, cpu_slots_cap=4, confidence=0.95, cells=cells,
              status="Forecast only: no timed pilot, memory profile, realized independent case counts, or stage-rank/fidelity witnessed yet. Wilson scenario screens only exercise the primary C-ONE anchor rule under its iid working case model.",
              cpu_hours_forecast_with_fixed_and_reserve=7+sum(c["outer_units"]*c["cpu_seconds_per_unit"]/3600 for c in cells),
              simulation=dict(seed=SEED, scenario_trials=TRIALS, alpha_tail=alpha_tail,
                              exact_examples=[bounds(n) for n in [140,150,200,400]],
                              caution="Bonferroni simultaneous bound does not need model-cell independence. Simulation does not calibrate secondary bootstrap/conditional/subgroup rules or support superpopulation claims."))
emit("regime_plan.json", regime)

# Separate exact C-AGREE anchor planning scenarios, not an estimated study risk.
# Conditional on A, known wrong and possible wrong each have marginal binomial
# counts under the working i.i.d. case model; need no independence between them.
N_AGREE_CELLS = sum(m != "LR" for _,m,_ in P)
AGREE_TAIL = 0.05 / (2*N_AGREE_CELLS)
MIN_AGREE = 51

def bounds_agree(wrong, unknown, agree, tail=AGREE_TAIL):
    if agree == 0:
        return None
    lo = beta.ppf(tail, wrong, agree - wrong + 1) if wrong else 0.0
    possible = wrong + unknown
    hi = beta.ppf(1-tail, possible+1, agree-possible) if possible < agree else 1.0
    return [float(lo), float(hi)]


def agree_critical(a):
    k = np.arange(a+1)
    low_candidates = k[binom.cdf(k,a,.10) <= AGREE_TAIL] if a >= MIN_AGREE else []
    high_candidates = k[binom.sf(k-1,a,.10) < AGREE_TAIL] if a else []
    return (int(max(low_candidates)) if len(low_candidates) else -1,
            int(min(high_candidates)) if len(high_candidates) else a+1)

assert N_AGREE_CELLS == 5
assert bounds_agree(0,0,50)[1] > .10 >= bounds_agree(0,0,51)[1]
assert bounds_agree(0,1,51)[1] > .10
assert bounds_agree(0,0,0) is None
assert abs(bounds_agree(0,0,20,.025)[1] - .1684) < 1e-4
assert all(agree_critical(a)[0] >= 0 or a < MIN_AGREE for a in range(401))

def anchor_resolution(n,q,r,u):
    a = np.arange(n+1)
    lo,hi = np.array([agree_critical(int(k)) for k in a]).T
    mass = binom.pmf(a,n,q)
    return dict(n=n, agreement_rate=q, conditional_true_wrong_rate=r, oracle_unknown_rate=u,
                chance_minimum_support=float(binom.sf(MIN_AGREE-1,n,q)),
                chance_low_risk_call=float(np.sum(mass * binom.cdf(lo,a,u+(1-u)*r))),
                chance_high_risk_call=float(np.sum(mass * binom.sf(hi-1,a,(1-u)*r))))

emit("agreement_resolution.json", dict(tail=AGREE_TAIL, minimum_low_risk_agree=MIN_AGREE,
    status="Exact planning arithmetic under stipulated iid rates and missing-at-random scenarios, not evidence about assumed event rates or support in the actual data; missing-at-random is NOT needed for study bounds.",
    checks={"zero_of_20_at_pointwise95": bounds_agree(0,0,20,.025),
            "zero_of_50_at_family95": bounds_agree(0,0,50),
            "zero_of_51_at_family95": bounds_agree(0,0,51),
            "zero_known_one_unknown_of_51_at_family95": bounds_agree(0,1,51)},
    scenarios=[anchor_resolution(n,q,r,u) for n in (150,200,400) for q in (.20,.50,.80)
               for r in (.01,.03,.10,.20) for u in (0.0,.02)]))
