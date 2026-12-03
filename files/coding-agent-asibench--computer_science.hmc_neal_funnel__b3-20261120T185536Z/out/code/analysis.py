#!/usr/bin/env python
"""Transition-kernel forensic analysis (deterministic, reproducible).

Pipeline
  1. audit the six anonymous candidate kernels (energy, reversibility, volume, panel chains)
  2. pick the valid kernel by validity score and label every candidate's failure mode
  3. infer the valid transition map (symmetric splitting integrator) from its observed proposals
  4. replay the supplied production + held-out transition streams with the inferred map
  5. write diagnostics, tables and the overview figure under results/
"""
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

# --------------------------------------------------------------------------- inputs
manifest = json.load(open(os.path.join(DATA, "target_manifest.json")))
sched = json.load(open(os.path.join(DATA, "transition_schedule.json")))
bundle = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
panel = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))

DIM = manifest["dimension"]
SIGMA_V = manifest["sigma_v"]
CH = manifest["sampler_chart"]
MAT = np.array(CH["matrix"])
SHIFT = np.array(CH["shift"])
WARP = CH["warp_strength"]
PHASE = np.array(CH["warp_phase"])
GINV = np.array(manifest["kinetic_metric"]["inverse_mass_matrix"])  # G in K = 0.5 p^T G p
CAND_IDS = [str(c) for c in manifest["public_candidate_ids"]]


# --------------------------------------------------------------------------- target
def to_u(q):
    return (q - SHIFT) @ MAT.T


def to_centered(q):
    u = to_u(q)
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WARP * np.sin(u[..., :1] + PHASE)
    return c


def potential(q):
    c = to_centered(q)
    v, x = c[..., 0], c[..., 1:]
    return (0.5 * (v / SIGMA_V) ** 2 + 0.5 * (DIM - 1) * v
            + 0.5 * np.exp(-v) * np.sum(x ** 2, axis=-1))


def grad_potential(q):
    u = to_u(q)
    c = to_centered(q)
    v, x = c[..., 0], c[..., 1:]
    gc = np.empty_like(c)
    gc[..., 0] = v / SIGMA_V ** 2 + 0.5 * (DIM - 1) - 0.5 * np.exp(-v) * np.sum(x ** 2, axis=-1)
    gc[..., 1:] = np.exp(-v)[..., None] * x
    gu = gc.copy()
    gu[..., 0] = gc[..., 0] + WARP * np.sum(gc[..., 1:] * np.cos(u[..., :1] + PHASE), axis=-1)
    return gu @ MAT


def hamiltonian(q, p):
    return potential(q) + 0.5 * np.einsum("...i,ij,...j->...", p, GINV, p)


def residuals_z(centered):
    v, x = centered[..., 0], centered[..., 1:]
    z = np.empty_like(centered)
    z[..., 0] = v / SIGMA_V
    z[..., 1:] = np.exp(-v / 2)[..., None] * x
    return z


# --------------------------------------------------------------------------- diagnostics
def split_rhat(chains):
    chains = np.asarray(chains, float)
    n = chains.shape[1] // 2
    s = np.concatenate([chains[:, :n], chains[:, n:2 * n]], axis=0)
    m = s.shape[0]
    w = s.var(axis=1, ddof=1).mean()
    b = n * s.mean(axis=1).var(ddof=1)
    var_plus = (n - 1) / n * w + b / n
    return float(np.sqrt(var_plus / w))


def ess_ips(chains):
    """Multi-chain ESS with Geyer's initial positive sequence (paired sums)."""
    chains = np.asarray(chains, float)
    m, n = chains.shape
    xc = chains - chains.mean(axis=1, keepdims=True)
    nfft = 1 << (2 * n - 1).bit_length()
    f = np.fft.rfft(xc, nfft, axis=1)
    acov = np.fft.irfft(f * np.conj(f), nfft, axis=1)[:, :n] / n
    acov = acov * n / (n - 1.0)  # unbiased-style scaling so lag 0 equals sample variance
    w = acov[:, 0].mean()
    b = n * chains.mean(axis=1).var(ddof=1) if m > 1 else 0.0
    var_plus = (n - 1) / n * w + b / n
    if var_plus <= 0:
        return float(m * n)
    rho = 1.0 - (w - acov.mean(axis=0)) / var_plus
    rho[0] = 1.0
    tau = -1.0
    t = 0
    prev = np.inf
    while t + 1 < n:
        pair = rho[t] + rho[t + 1]
        if pair < 0:
            break
        pair = min(pair, prev)  # monotone sequence
        tau += 2.0 * pair
        prev = pair
        t += 2
    tau = max(tau, 1.0 / np.log10(max(m * n, 10)))
    return float(m * n / tau)


def linear(err, full, zero):
    return float(np.clip((zero - err) / (zero - full), 0.0, 1.0))


# --------------------------------------------------------------------------- candidate audit
ladder = bundle["step_size_ladder"]
probe_q, probe_p = bundle["probe_states"], bundle["probe_momenta"]
prop_q, prop_p = bundle["proposal_states"], bundle["proposal_momenta"]
rev_q, rev_p = bundle["reverse_states"], bundle["reverse_momenta"]
vol_in, vol_out = bundle["volume_input"], bundle["volume_output"]
base_idx = int(np.argmin(np.abs(ladder - sched["step_size"])))
H_probe = hamiltonian(probe_q, probe_p)
bundle_ids = [str(c) for c in bundle["candidate_ids"]]
panel_ids = [str(c) for c in panel["candidate_ids"]]

rows = []
extra = {}
for cid in CAND_IDS:
    ib, ip = bundle_ids.index(cid), panel_ids.index(cid)
    rmse_by_step = np.array([
        np.sqrt(np.mean((hamiltonian(prop_q[ib, s], prop_p[ib, s]) - H_probe) ** 2))
        for s in range(len(ladder))])
    slope = float(np.polyfit(np.log(ladder), np.log(rmse_by_step), 1)[0])
    rev_err = (np.linalg.norm(rev_q[ib, base_idx] - probe_q, axis=1)
               + np.linalg.norm(rev_p[ib, base_idx] + probe_p, axis=1))
    X = np.c_[vol_in, np.ones(len(vol_in))]
    coef = np.linalg.lstsq(X, vol_out[ib], rcond=None)[0]
    sign, logabsdet = np.linalg.slogdet(coef[:-1].T)
    vs = panel["panel_centered_samples"][ip][..., 0]
    acc = float(np.mean(panel["panel_accepted"][ip]))
    row = dict(
        candidate_id=cid, energy_rmse=float(rmse_by_step[base_idx]), energy_slope=slope,
        reverse_p95=float(np.percentile(rev_err, 95)), volume_logdet_abs=float(abs(logabsdet)),
        acceptance_rate=acc, panel_mean_v=float(vs.mean()), panel_var_v=float(vs.var(ddof=1)),
        panel_ess_v=ess_ips(vs), panel_rhat_v=split_rhat(vs))
    row["validity_score"] = (
        0.24 * linear(row["energy_rmse"], 0.01, 0.18)
        + 0.24 * linear(row["reverse_p95"], 1e-8, 5e-3)
        + 0.20 * linear(row["volume_logdet_abs"], 1e-5, 0.08)
        + 0.16 * linear(abs(row["panel_var_v"] - SIGMA_V ** 2) / SIGMA_V ** 2, 0.08, 0.55)
        + 0.16 * linear(abs(0.82 - acc), 0.25, 0.80))
    rows.append(row)
    extra[cid] = dict(signed_logdet=float(logabsdet), rmse_by_step=rmse_by_step.tolist())

COLS = ["candidate_id", "energy_rmse", "energy_slope", "reverse_p95", "volume_logdet_abs",
        "acceptance_rate", "panel_mean_v", "panel_var_v", "panel_ess_v", "panel_rhat_v",
        "validity_score"]
with open(os.path.join(OUT, "kernel_audit.csv"), "w") as fh:
    fh.write(",".join(COLS) + "\n")
    for r in rows:
        fh.write(",".join(r[c] if c == "candidate_id" else repr(float(r[c])) for c in COLS) + "\n")

selected = max(rows, key=lambda r: r["validity_score"])["candidate_id"]
sel_b = bundle_ids.index(selected)


# --------------------------------------------------------------------------- map inference
def run_splitting(seq, q, p, eps, n_steps):
    """Apply `n_steps` repetitions of a stage list [('q'|'p', coef), ...]."""
    for _ in range(n_steps):
        for kind, c in seq:
            if kind == "q":
                q = q + (c * eps) * (p @ GINV)
            else:
                p = p - (c * eps) * grad_potential(q)
    return q, p


def scheme_stages(theta, free_center_kick=False):
    """Symmetric 5-drift / 4-kick splitting (drift first).

    theta = (d1, d2, k1[, k3]); drifts d1,d2,(.5-d1-d2) mirrored, kicks k1,(.5-k1-k3/2),k3 mirrored.
    With k3 = 0 this is the 3-parameter family: kicks (k1, .5-k1, .5-k1, k1).
    """
    d1, d2, k1 = theta[:3]
    k3 = theta[3] if free_center_kick else 0.0
    k2 = 0.5 - k1 - 0.5 * k3
    d3 = 0.5 - d1 - d2
    return [("q", d1), ("p", k1), ("q", d2), ("p", k2), ("q", d3), ("p", k3), ("q", d3),
            ("p", k2), ("q", d2), ("p", k1), ("q", d1)]


L_BASE = sched["integration_steps"]
sel_prop_q, sel_prop_p = prop_q[sel_b], prop_p[sel_b]


def fit_loss(theta, probes, steps, free=False):
    seq = scheme_stages(theta, free)
    tot = 0.0
    with np.errstate(all="ignore"):
        for s in steps:
            q, p = run_splitting(seq, probe_q[probes], probe_p[probes], ladder[s], L_BASE)
            tot += np.mean((q - sel_prop_q[s][probes]) ** 2) + np.mean((p - sel_prop_p[s][probes]) ** 2)
    return tot if np.isfinite(tot) else 1e9


def nelder_mead(f, x0, step, iters):
    n = len(x0)
    S = [np.array(x0, float)]
    for i in range(n):
        x = np.array(x0, float)
        x[i] += step
        S.append(x)
    F = [f(x) for x in S]
    for _ in range(iters):
        o = np.argsort(F)
        S = [S[i] for i in o]
        F = [F[i] for i in o]
        c = np.mean(S[:-1], axis=0)
        xr = c + (c - S[-1])
        fr = f(xr)
        if fr < F[0]:
            xe = c + 2 * (c - S[-1])
            fe = f(xe)
            S[-1], F[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < F[-2]:
            S[-1], F[-1] = xr, fr
        else:
            xc = c + 0.5 * (S[-1] - c)
            fc = f(xc)
            if fc < F[-1]:
                S[-1], F[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    S[i] = S[0] + 0.5 * (S[i] - S[0])
                    F[i] = f(S[i])
    i = int(np.argmin(F))
    return S[i], F[i]


def levenberg_marquardt(theta, free=False, iters=12):
    """Gauss-Newton polish on the full residual vector (all probes, all ladder steps, q and p)."""
    allp = np.arange(probe_q.shape[0])

    def resid(th):
        seq = scheme_stages(th, free)
        out = []
        for s in range(len(ladder)):
            q, p = run_splitting(seq, probe_q, probe_p, ladder[s], L_BASE)
            out += [(q - sel_prop_q[s]).ravel(), (p - sel_prop_p[s]).ravel()]
        return np.concatenate(out)

    th = np.array(theta, float)
    r = resid(th)
    lam = 1e-6
    for _ in range(iters):
        J = np.empty((r.size, th.size))
        for j in range(th.size):
            h = 1e-6
            e = np.zeros_like(th)
            e[j] = h
            J[:, j] = (resid(th + e) - resid(th - e)) / (2 * h)
        step = np.linalg.solve(J.T @ J + lam * np.eye(th.size), -J.T @ r)
        r_new = resid(th + step)
        if r_new @ r_new < r @ r:
            th, r, lam = th + step, r_new, lam * 0.3
        else:
            lam *= 10
    cov = np.linalg.inv(J.T @ J) * (r @ r) / (r.size - th.size)
    return th, float(np.sqrt(np.mean(r ** 2))), np.sqrt(np.diag(cov))


rng = np.random.default_rng(20240607)
sub = np.arange(0, probe_q.shape[0], 3)
# coarse seeded random search (moderate-coefficient box) -> best starts -> Nelder-Mead -> LM polish;
# every polished candidate is scored on the full evidence and the lowest-residual one is kept.
cand = rng.uniform([0.0, 0.0, -0.25], [0.6, 0.6, 0.25], size=(600, 3))
coarse = np.array([fit_loss(t, sub[:8], [0, 1]) for t in cand])
starts = cand[np.argsort(coarse)[:8]]
fits = []
for st in starts:
    th, fv = nelder_mead(lambda t: fit_loss(t, sub, [0, 1, 2]), st, 0.05, 300)
    fits.append(levenberg_marquardt(th, iters=25))
theta3, rms3, sd3 = min(fits, key=lambda f: f[1])
all_fit_rms = [float(f[1]) for f in fits]
print("multistart", [(np.round(f[0],4).tolist(), float(f[1])) for f in fits], flush=True)

# diagnostic: release the centre kick (k3) and confirm it is consistent with zero
theta4, rms4, sd4 = levenberg_marquardt(np.r_[theta3, 0.0], free=True, iters=6)

# baseline comparison: plain leapfrog (kick-drift-kick) residual on the same evidence
lf = [("p", 0.5), ("q", 1.0), ("p", 0.5)]
lf_rms = float(np.sqrt(np.mean(np.concatenate([
    (run_splitting(lf, probe_q, probe_p, ladder[s], L_BASE)[0] - sel_prop_q[s]).ravel()
    for s in range(len(ladder))]) ** 2)))
noise_rms = float(np.sqrt(np.mean(np.concatenate([
    (rev_q[sel_b, s] - probe_q).ravel() for s in range(len(ladder))]) ** 2)))

STAGES = scheme_stages(theta3)


def transition(q, p, eps, n_steps):
    with np.errstate(all="ignore"):
        return run_splitting(STAGES, q, p, eps, n_steps)


# ---- failure-mode labelling from candidate evidence + replay signatures
def replay_signature(cid):
    """Compare a candidate's base-step proposal with the inferred valid map."""
    ib = bundle_ids.index(cid)
    q, p = transition(probe_q, probe_p, ladder[base_idx], L_BASE)
    dq, dp = prop_q[ib, base_idx] - q, prop_p[ib, base_idx] - p
    gp = ladder[base_idx] * (p @ GINV)
    k = float((dq * gp).sum() / (gp * gp).sum())
    q_rms = float(np.sqrt(np.mean(dq ** 2)))
    return dict(q_rms=q_rms, p_rms=float(np.sqrt(np.mean(dp ** 2))),
                q_resid_after_final_drift_rms=float(np.sqrt(np.mean((dq - k * gp) ** 2))),
                final_drift_coefficient=k)


by_id = {r["candidate_id"]: r for r in rows}
labels, signatures = {}, {}
noise_tol = 1e-3
for cid in CAND_IDS:
    r, sg = by_id[cid], replay_signature(cid)
    signatures[cid] = sg
    slog = extra[cid]["signed_logdet"]
    if cid == selected:
        labels[cid] = "valid_transition"
    elif slog < -0.08:
        labels[cid] = "volume_loss"  # contracting phase-space map (damping)
    elif slog > 0.08:
        labels[cid] = "energy_drift"  # expanding map, energy error grows without bound
    elif r["reverse_p95"] < 5e-3 and r["energy_rmse"] > 0.18:
        labels[cid] = "coordinate_mismatch"  # exactly reversible/volume-preserving but wrong potential
    elif sg["p_rms"] < noise_tol and sg["q_rms"] > noise_tol and sg["q_resid_after_final_drift_rms"] < noise_tol:
        labels[cid] = "terminal_imbalance"  # momentum exact, final position drift off
    else:
        labels[cid] = "delayed_response"  # volume preserving but not reversible, lagged force response
assert sorted(labels.values()) == sorted(
    ["valid_transition", "energy_drift", "terminal_imbalance", "delayed_response",
     "coordinate_mismatch", "volume_loss"]), labels
json.dump(labels, open(os.path.join(OUT, "failure_modes.json"), "w"), indent=2)

json.dump(dict(
    selected_candidate_id=selected,
    failure_mode=labels[selected],
    validity_score=by_id[selected]["validity_score"],
    transition_family="symmetric 5-drift/4-kick splitting (drift first), inferred from candidate proposals",
    stages=[[k, float(c)] for k, c in STAGES],
    parameters=dict(d1=float(theta3[0]), d2=float(theta3[1]), k1=float(theta3[2])),
    parameter_std_errors=[float(s) for s in sd3],
    fit_rms_residual=rms3, all_multistart_rms=all_fit_rms, free_center_kick_fit=dict(theta=[float(t) for t in theta4], rms=rms4),
    leapfrog_rms_residual=lf_rms, observation_noise_rms=noise_rms,
    production_step_size=sched["step_size"], production_integration_steps=sched["integration_steps"],
    holdout_step_size=sched["holdout_step_size"],
    holdout_integration_steps=sched["holdout_integration_steps"],
    candidate_replay_signatures=signatures), open(os.path.join(OUT, "selected_kernel.json"), "w"), indent=2)


# --------------------------------------------------------------------------- replays
def replay(q_init, momenta, uniforms, eps, n_steps):
    n_chains, n_trans = uniforms.shape
    q = q_init.copy()
    acc_lat = np.empty((n_chains, n_trans, DIM))
    prop_lat = np.empty_like(acc_lat)
    dh = np.empty((n_chains, n_trans))
    ap = np.empty_like(dh)
    ac = np.empty(dh.shape, dtype=bool)
    for t in range(n_trans):
        p = momenta[:, t]
        qn, pn = transition(q, p, eps, n_steps)
        d = hamiltonian(qn, pn) - hamiltonian(q, p)
        with np.errstate(over="ignore"):
            a_prob = np.where(np.isfinite(d), np.minimum(1.0, np.exp(-d)), 0.0)
        a = uniforms[:, t] < a_prob
        q = np.where(a[:, None], qn, q)
        acc_lat[:, t], prop_lat[:, t], dh[:, t], ap[:, t], ac[:, t] = q, qn, d, a_prob, a
    return acc_lat, prop_lat, dh, ap, ac


q_init = np.load(os.path.join(DATA, "initial_latent_states.npy"))
mom = np.load(os.path.join(DATA, "transition_momenta.npy"))
uni = np.load(os.path.join(DATA, "transition_uniforms.npy"))
acc_lat, prop_lat, dh, ap, ac = replay(q_init, mom, uni, sched["step_size"], sched["integration_steps"])

NA, NW, NK = sched["audit_transitions"], sched["warmup_transitions"], sched["kept_transitions"]
np.savez(os.path.join(OUT, "transition_audit.npz"), accepted_latent=acc_lat[:, :NA],
         proposal_latent=prop_lat[:, :NA], delta_h=dh[:, :NA], accept_prob=ap[:, :NA],
         accepted=ac[:, :NA])

hq0 = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
hmom = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
huni = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
h_acc, h_prop, h_dh, h_ap, h_ac = replay(hq0, hmom, huni, sched["holdout_step_size"],
                                         sched["holdout_integration_steps"])
NH = sched["holdout_audit_transitions"]
np.savez(os.path.join(OUT, "holdout_transition_audit.npz"), accepted_latent=h_acc[:, :NH],
         proposal_latent=h_prop[:, :NH], delta_h=h_dh[:, :NH], accept_prob=h_ap[:, :NH],
         accepted=h_ac[:, :NH])
np.save(os.path.join(OUT, "holdout_terminal_states.npy"), h_acc[:, -1])

# --------------------------------------------------------------------------- production outputs
latent = acc_lat[:, NW:NW + NK]
cent = to_centered(latent)
np.save(os.path.join(OUT, "latent_samples.npy"), latent)
np.save(os.path.join(OUT, "samples.npy"), cent)

with open(os.path.join(OUT, "energy_diagnostics.csv"), "w") as fh:
    fh.write("chain_id,acceptance_rate,mean_abs_delta_h,p95_abs_delta_h,max_abs_delta_h\n")
    for c in range(dh.shape[0]):
        a = np.abs(dh[c])
        fh.write(f"{c},{float(ac[c].mean())!r},{float(a.mean())!r},{float(np.percentile(a, 95))!r},{float(a.max())!r}\n")

v = cent[..., 0]
rad2 = np.sum(cent[..., 1:] ** 2, axis=-1)
bins = [l.strip().split(",") for l in open(os.path.join(DATA, "profile_bins.csv")).read().strip().splitlines()[1:]]
bins = [(int(b[0]), float(b[1]), float(b[2])) for b in bins]
vf, rf = v.ravel(), rad2.ravel()
prof = []
for k, (bid, lo, hi) in enumerate(bins):
    m = (vf >= lo) & ((vf < hi) | ((k == len(bins) - 1) & (vf <= hi)))
    n = int(m.sum())
    prof.append((bid, lo, hi, n, n / vf.size,
                 float(vf[m].mean()) if n else float("nan"),
                 float(rf[m].mean()) if n else float("nan"),
                 float((DIM - 1) * np.exp(vf[m]).mean()) if n else float("nan")))
with open(os.path.join(OUT, "funnel_profile.csv"), "w") as fh:
    fh.write("bin_id,v_left,v_right,count,fraction,mean_v,mean_radius2,expected_radius2\n")
    for r in prof:
        fh.write(",".join(str(x) for x in r) + "\n")

z = residuals_z(cent).reshape(-1, DIM)
adh = np.abs(dh)
diag = dict(
    mean_v=float(vf.mean()), var_v=float(vf.var(ddof=1)), mean_radius2=float(rf.mean()),
    split_rhat_v=split_rhat(v), ess_v=ess_ips(v),
    split_rhat_radius2=split_rhat(rad2), ess_radius2=ess_ips(rad2),
    overall_acceptance_rate=float(ac.mean()),
    chain_acceptance_rates=[float(x) for x in ac.mean(axis=1)],
    mean_abs_delta_h=float(adh.mean()), p95_abs_delta_h=float(np.percentile(adh, 95)),
    max_abs_delta_h=float(adh.max()),
    latent_mean_abs_max=float(np.max(np.abs(z.mean(axis=0)))),
    latent_var_abs_max=float(np.max(np.abs(z.var(axis=0, ddof=1) - 1.0))),
    left_tail_prob_v_lt_minus5=float(np.mean(vf < -5)),
    right_tail_prob_v_gt_5=float(np.mean(vf > 5)),
    notes=("acceptance and |delta_h| statistics use all transitions (warmup + kept), matching the "
           "candidate-panel convention; sample statistics use kept transitions only; "
           "latent_var_abs_max = max_j |var(z_j) - 1|; audit npz files hold the first "
           "audit_transitions transitions."))
json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=2)

# --------------------------------------------------------------------------- figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#222222", "#6b6b6b", "#e4e4e4"
CAT = ["#0072B2", "#D55E00", "#009E73", "#CC79A7"]
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6})
fig, ax = plt.subplots(2, 3, figsize=(14, 8), constrained_layout=True)

a = ax[0, 0]
for c in range(v.shape[0]):
    a.plot(np.arange(NW, NW + NK), v[c], lw=0.7, color=CAT[c], label=f"chain {c}")
a.set(title="Kept v trace", xlabel="transition", ylabel="v")
a.legend(frameon=False, ncol=2)

a = ax[0, 1]
for c in range(v.shape[0]):
    a.scatter(v[c], np.log(rad2[c] + 1e-12), s=3, alpha=0.4, color=CAT[c], linewidths=0)
vv = np.linspace(-8, 8, 100)
a.plot(vv, np.log((DIM - 1) * np.exp(vv)), color=INK, lw=1.2, label="log E[r²|v]")
a.set(title="Funnel (centered)", xlabel="v", ylabel="log r²")
a.legend(frameon=False)

a = ax[0, 2]
ok = [r for r in prof if r[3] > 0]
a.plot([r[5] for r in ok], [r[7] for r in ok], "o-", color=INK, lw=1.2, label="expected (D-1)·mean(e^v)")
a.plot([r[5] for r in ok], [r[6] for r in ok], "s--", color=CAT[1], lw=1.2, label="observed mean r²")
a.set_yscale("log")
a.set(title="Funnel profile by v-bin", xlabel="bin mean v", ylabel="r²")
a.legend(frameon=False)

a = ax[1, 0]
ids = [r["candidate_id"] for r in rows]
sc = [r["validity_score"] for r in rows]
cols = [CAT[0] if i == selected else "#b5b5b5" for i in ids]
a.bar(range(len(ids)), sc, color=cols, width=0.6)
a.set_xticks(range(len(ids)))
a.set_xticklabels([f"{i[-2:]}\n{labels[i].replace('_', chr(10))}" for i in ids], fontsize=7)
a.set(title="Candidate validity score (selected in blue)", ylim=(0, 1.05))

a = ax[1, 1]
a.hist(np.clip(dh.ravel(), -3, 3), bins=60, color=CAT[0])
a.set(title="Production ΔH (clipped to ±3)", xlabel="ΔH", ylabel="count")
a.set_yscale("log")

a = ax[1, 2]
for s in range(1):
    for r in rows:
        a.loglog(ladder, extra[r["candidate_id"]]["rmse_by_step"], "o-", ms=3, lw=1,
                 color=CAT[0] if r["candidate_id"] == selected else "#b5b5b5")
a.set(title="Energy RMSE vs step size (selected in blue)", xlabel="step size", ylabel="RMSE")
fig.savefig(os.path.join(OUT, "overview.png"), dpi=130)

print("selected:", selected)
print(json.dumps(labels, indent=1))
print("fit params", theta3, "sd", sd3, "rms", rms3, "noise", noise_rms, "leapfrog rms", lf_rms)
print("free-k3 fit", theta4, rms4)
print(json.dumps({k: v_ for k, v_ in diag.items() if k != "notes"}, indent=1))
