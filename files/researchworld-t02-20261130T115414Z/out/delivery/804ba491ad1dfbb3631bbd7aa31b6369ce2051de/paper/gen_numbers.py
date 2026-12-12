"""Write paper/numbers.tex: every number the text quotes, read from the delivered tables in results/.

Run from the repository root:  python3 -I paper/gen_numbers.py
The text uses \\num{key}; a key without a value prints as ?? so a missing delivery is visible in the build, not silently dropped.
"""
import json
import os
import sys

import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "paper", "numbers.tex")
V = {}


def read(name):
    p = os.path.join(RES, name)
    return pd.read_csv(p) if os.path.exists(p) else None


def fmt(x, nd=2):
    if x is None or pd.isna(x):
        return "?"
    if x == float("inf"):
        return r"$\infty$"
    s = f"{x:.{nd}f}"
    return s.replace("-", "$-$") if s.startswith("-") else s


def put(key, x, nd=2):
    V[key] = fmt(x, nd)


def interval(key, v, lo, hi, nd=2):
    put(key, v, nd); put(key + "lo", lo, nd); put(key + "hi", hi, nd)
    V[key + "ci"] = f"{fmt(v, nd)} [{fmt(lo, nd)}, {fmt(hi, nd)}]"


# ------------------------------------------------------------------ the scorecard (P5 and P3 at the last look, P4, P6)
sc = read("scorecard.csv").set_index("id")
r = sc.loc["H-opt (flat in d, as written)"]
interval("hopt", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 3)
r = sc.loc["P5 mu-P-like contrast vs R_hat (unpaired, joint b)"]
interval("pfive", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P5 paired (sensitivity)"]
interval("pfivepaired", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P5 b64-only (sensitivity)"]
interval("pfiveb", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P5 init-scale alpha=0.5"]
interval("initlow", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P5 init-scale alpha=2"]
interval("inithigh", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P3 (ii) same b at d=64 and d=256"]
interval("pthreeii", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P3 (ii') same b at d=64 and d=128"]
interval("pthreeiip", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 1)
r = sc.loc["P3 (iii) m256 = m128^2"]
interval("pthreeiii", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P3a m* at d=256 (weak, reported only)"]
interval("pthreea", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 0)
r = sc.loc["P4 norm state ||theta(t_gen)|| in [65, 80]"]
put("pfourfrac", r.conf_value, 3); V["pfourn"] = str(int(float(r.n_conf)))
V["pfourout"] = str(int(round(float(r.n_conf) * (1 - r.conf_value))))
r = sc.loc["P6 noise falls with width (SD ratio d128/d64)"]
interval("psixhalf", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P6 noise falls with width (SD ratio d256/d64)"]
interval("psixfull", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
r = sc.loc["P2 d=32"]
interval("ptwo", r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 1)
for k in ("P1 d=48", "P1 d=192", "P1 d=320"):
    r = sc.loc[k]
    interval("pone" + k[-3:].strip("="), r.conf_value, r.conf_ci_lo, r.conf_ci_hi, 2)
V["looks"] = "two"

# ------------------------------------------------------------------ decisions and quantities (last look)
dec = read("summary/P3_P5_decisions.csv"); last = dec.iloc[-1]
V["seedslook"] = str(last.seeds)
put("mupratio", last.observed_mup_ratio, 2); put("rhat", last.Rhat, 2); put("rhatlo", last.Rhat_ci95_lo, 2); put("rhathi", last.Rhat_ci95_hi, 2)
V["rhatci"] = f"{fmt(last.Rhat, 2)} [{fmt(last.Rhat_ci95_lo, 2)}, {fmt(last.Rhat_ci95_hi, 2)}]"
V["nowidtheffect"] = str(last.no_width_effect_claim_allowed)
first = dec.iloc[0]
interval("pfivefirst", first.P5_exp_z, first.P5_ci95_lo, first.P5_ci95_hi, 2)
V["pfivefirstverdict"] = str(first.P5_verdict)
q = read("summary/P3_P5_quantities.csv"); q = q[q.seeds == last.seeds].set_index("quantity")
for k, nd in (("s", 2), ("b", 2), ("gamma", 2), ("b64", 2), ("b128", 2), ("b256", 2), ("std_ratio", 2), ("Rhat_b64only", 2), ("Rhat_d128", 2)):
    interval("q" + k.replace("_", ""), q.loc[k, "value"], q.loc[k, "ci95_lo"], q.loc[k, "ci95_hi"], nd)
put("qstdratioinv", 1 / q.loc["std_ratio", "value"], 2)
# fraction of the log effect that the control removes: 1 - ln(mup ratio) / ln(std ratio)
import math
V["controlremoves"] = fmt(1 - math.log(last.observed_mup_ratio) / math.log(q.loc["std_ratio", "value"]), 2)
V["controlremains"] = fmt(math.log(last.observed_mup_ratio) / math.log(q.loc["std_ratio", "value"]), 2)
pc = read("summary/P5_primary_contrasts.csv")
x = pc[(pc.arm == "standard") & (pc.contrast == "256_over_64") & (pc.seeds == "seeds <= 119")].iloc[0]
interval("stdratio", x.point, x.lo95, x.hi95, 3); V["stdn256"] = str(int(x.n_256)); V["stdn64"] = str(int(x.n_64))
x = pc[(pc.arm == "mup") & (pc.contrast == "256_over_64") & (pc.seeds == "seeds <= 119")].iloc[0]
interval("mupratiofull", x.point, x.lo95, x.hi95, 2); V["mupn256"] = str(int(x.n_256)); V["mupn64"] = str(int(x.n_64))
x = pc[(pc.arm == "standard") & (pc.contrast.str.startswith("320_over_96"))].iloc[0]
interval("secratio", x.point, x.lo95, x.hi95, 2)
cl = json.loads(last.cells_n)
V["nlrsixfour"] = str(cl["lr64_6"]); V["nlrfourtwo"] = str(cl["lr256_4"])

# ------------------------------------------------------------------ P1, P2, widths
p1t = read("summary/P1_fit.csv")
p1 = p1t[p1t.role.str.startswith("verdict")].iloc[0]
interval("poneexp", p1.exponent, p1.exponent_ci95_lo, p1.exponent_ci95_hi, 2)
interval("ponequad", p1.quad_coef, p1.quad_ci95_lo, p1.quad_ci95_hi, 2)
V["poneruns"] = str(int(p1.n_runs)); V["ponecens"] = str(int(p1.n_censored_not_used))
for tag, (dmin, fit) in {"pcens": (24, "per width, censoring-aware"), "psixteen": (16, "per run"), "pthirtytwo": (32, "per run"), "pfortyeight": (48, "per run")}.items():
    q = p1t[(p1t.d_min == dmin) & (p1t.fit == fit) & ~p1t.role.str.startswith("verdict")].iloc[0]
    interval(tag + "exp", q.exponent, q.exponent_ci95_lo, q.exponent_ci95_hi, 2)
    interval(tag + "quad", q.quad_coef, q.quad_ci95_lo, q.quad_ci95_hi, 2)
    V[tag + "runs"] = str(int(q.n_runs))
ng = json.loads(p1.n_generalised_by_cap_per_width)
V["gen24"] = f"{ng['24'][0]} of {ng['24'][1]}"; V["gen32"] = f"{ng['32'][0]} of {ng['32'][1]}"
wp = read("summary/P1_P2_width_predictions.csv").set_index("width")
for w in (16, 24, 32, 48, 192, 320):
    r = wp.loc[w]
    interval(f"w{w}", r.central, r.ci_lo, r.ci_hi, 1 if w <= 32 else 2)
    V[f"w{w}n"] = str(int(r.n)); V[f"w{w}cens"] = str(int(r.n_censored)); V[f"w{w}cap"] = str(int(r.tau_cap))
cells = read("summary/primary_cells.csv")                  # standard cells; the 20-seed d=64 cell is the "seeds <= 119" row
if cells is not None:
    cells = cells[cells.arm == "standard"].sort_values("seeds").drop_duplicates(["width", "metric"], keep="last")
    c = cells[cells.metric == "delta_tau"].set_index("width")
    for w, r in c.iterrows():
        interval(f"cell{int(w)}", r.value, r.ci_lo, r.ci_hi, 2); V[f"cell{int(w)}n"] = str(int(r.n))
    cs = cells[cells.metric == "delta_steps"].set_index("width")
    for w, r in cs.iterrows():
        V[f"steps{int(w)}"] = fmt(r.value / 1000, 1)
p6 = read("summary/P6_noise.csv").set_index("width")
for w in (64, 128, 256, 320):
    put(f"sd{w}", p6.loc[w, "sd_ln_delta_tau"], 3)

# ------------------------------------------------------------------ lr arm, P4 details, intervention arm, norm, capacity
lr = read("lr_multiplier.csv")
for _, r in lr.iterrows():
    key = f"lr{int(r.width)}m{str(r.lr_mult).replace('.', 'p')}"
    V[key] = fmt(r["median"] / 1000, 1); V[key + "n"] = str(int(r.n))
p4 = read("summary/P4_norm_state.csv")
std = p4[(p4.tag == "t1_main") & (p4.eta == 0.001) & (p4.lam == 1.0)].iloc[0]
V["pfourstdout"] = str(int(round(std.n_generalising_runs * (1 - std.frac_in_interval)))); V["pfourstdn"] = str(int(std.n_generalising_runs))
put("pfourstdmax", std.norm_gen_max, 1); put("pfourstdmed", std.norm_gen_median, 1)
m6 = p4[(p4.tag == "t1_lrmult") & (p4.eta == 0.006)].iloc[0]
V["pfoursixout"] = str(int(round(m6.n_generalising_runs * (1 - m6.frac_in_interval)))); V["pfoursixn"] = str(int(m6.n_generalising_runs)); put("pfoursixmax", m6.norm_gen_max, 1)
m4 = p4[(p4.tag == "t1_lrmult") & (p4.eta == 0.004)].iloc[0]
V["pfourfourout"] = str(int(round(m4.n_generalising_runs * (1 - m4.frac_in_interval)))); V["pfourfourn"] = str(int(m4.n_generalising_runs)); put("pfourfourmax", m4.norm_gen_max, 1)
mu = p4[p4.tag == "t1_mup"].iloc[0]
V["pfourmupn"] = str(int(mu.n_generalising_runs)); put("pfourmupmin", mu.norm_gen_min, 1); put("pfourmupmax", mu.norm_gen_max, 1)
V["pfourminall"] = fmt(p4.norm_gen_min.min(), 1)
ns = read("norm_slopes.csv").iloc[0]
interval("normslope", ns.slope, ns.ci_lo, ns.ci_hi, 3)
iv = read("interventions.csv")
for _, r in iv.iterrows():
    key = f"iv{int(r.width)}{'m' if r.kind == 'rescale_matched' else 'r'}{str(r.x).replace('.', 'p')}"
    interval(key, r.ratio, r.ci_lo, r.ci_hi, 2); V[key + "cens"] = str(int(r.n_censored)); V[key + "n"] = str(int(r.n))
cap = read("capacity.csv")
for _, r in cap.iterrows():
    if r.variant != "C_eff": continue
    key = f"cap{int(r.width)}"
    V[key] = f"{int(r.c_lo)}--{'' if pd.isna(r.c_hi) or r.c_hi == float('inf') else int(r.c_hi)}"
    put(key + "rholo", r.rho_lo, 1); put(key + "rhohi", r.rho_hi, 1)
    V[key + "lb"] = str(bool(r.lower_bound))
    V["ntrain"] = str(int(r.n_train_f03)); V["gridmax"] = str(int(r.grid_max))


# ------------------------------------------------------------------ scope arms (5 seeds per cell; KM median, 95 % interval of the median)
kc = read("km_cells.csv")
sc_ = kc[(kc.arch == "mlp") & (kc.seed_set == "confirmatory") & (kc.metric == "delta_tau") & (kc.tag == "t1_main") & (kc.param == "standard")]
for _, r in sc_.iterrows():
    if r.f == 0.5 and r.eta_lam == 0.001:
        interval(f"fhalf{int(r.width)}", r["median"], r.ci95_lo, r.ci95_hi, 1); V[f"fhalf{int(r.width)}n"] = str(int(r.n))
    if r.f == 0.3 and r.eta_lam == 0.003:
        interval(f"eltr{int(r.width)}", r["median"], r.ci95_lo, r.ci95_hi, 1); V[f"eltr{int(r.width)}n"] = str(int(r.n)); V[f"eltr{int(r.width)}cens"] = str(int(r.n_censored))
tf = pd.read_csv(os.path.join(RES, "runs.csv")); tf = tf[tf.tag == "tier0_tfref"]
V["tfn"] = str(len(tf)); V["tffit"] = f"{int(tf.t_fit.min())}--{int(tf.t_fit.max())}"
V["tfgen"] = f"{tf.t_gen.min() / 1000:.1f}--{tf.t_gen.max() / 1000:.1f}"
V["tfdelta"] = f"{tf.delta_tau.min():.1f}--{tf.delta_tau.max():.1f}"

# ------------------------------------------------------------------ scope arm: other operations and prime (10 seeds per cell, geometric means)
scc = read("summary/scope_contrasts.csv").set_index("task")
for task, key in (("add97", "refadd"), ("sub97", "sub"), ("mul97", "mul"), ("add113", "addp")):
    r = scc.loc[task]
    interval("scoperho" + key, r.rho_256_over_64, r.rho_ci95_lo, r.rho_ci95_hi, 2)
    if task != "add97":
        interval("scoperel" + key, r.rho_over_add97, r.rho_over_add97_ci95_lo, r.rho_over_add97_ci95_hi, 2)
        assert r.reading_vs_flat == "not flat" and r.reading_vs_add97 == "same"
scn = read("summary/scope_cells.csv")
V["scopeseeds"] = str(int(scn.n_runs.min())); V["scopecens"] = str(int(scn.n_censored.sum()))
for _, r in scn[scn.task == "add113"].iterrows():
    interval(f"scopeaddp{int(r.width)}", r.value, r.ci95_lo, r.ci95_hi, 1)

# ------------------------------------------------------------------ write
with open(OUT, "w") as fh:
    fh.write("% written by paper/gen_numbers.py from results/; do not edit\n")
    fh.write("\\makeatletter\n")
    fh.write("\\newcommand{\\num}[1]{\\ifcsname num@#1\\endcsname\\csname num@#1\\endcsname\\else{\\bfseries ??}\\fi}\n")
    for k in sorted(V):
        fh.write("\\expandafter\\def\\csname num@%s\\endcsname{%s}\n" % (k, V[k]))
    fh.write("\\makeatother\n")
print(len(V), "numbers ->", OUT, file=sys.stderr)
