#!/usr/bin/env python3
"""Deterministic transition-kernel forensic analysis.

Pipeline
1. Audit the six anonymous candidate kernels (energy error, reversibility, volume
   preservation, short panel chains) and score them.
2. Select the valid kernel and infer its transition map from the observed
   forward proposals: a palindromic position/momentum splitting whose stage
   coefficients are fitted to the proposal arrays (robust to the small
   observational perturbations), compared against textbook templates.
3. Label every candidate failure mode from the evidence.
4. Replay the supplied production and held-out streams with the inferred map and
   a Metropolis accept/reject step that uses the supplied uniforms.
5. Write diagnostics, tables and figure under results/.
"""
import csv
import json
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

LABELS = ["valid_transition", "energy_drift", "terminal_imbalance",
          "delayed_response", "coordinate_mismatch", "volume_loss"]

# --------------------------------------------------------------------------
# inputs
# --------------------------------------------------------------------------
with open(os.path.join(DATA, "target_manifest.json")) as fh:
    MANIFEST = json.load(fh)
with open(os.path.join(DATA, "transition_schedule.json")) as fh:
    SCHED = json.load(fh)

CHART = MANIFEST["sampler_chart"]
MAT = np.array(CHART["matrix"], dtype=float)
SHIFT = np.array(CHART["shift"], dtype=float)
WARP = float(CHART["warp_strength"])
PHASE = np.array(CHART["warp_phase"], dtype=float)
GINV = np.array(MANIFEST["kinetic_metric"]["inverse_mass_matrix"], dtype=float)
SIGMA_V = float(MANIFEST["sigma_v"])
DIM = int(MANIFEST["dimension"])
CAND_IDS = list(MANIFEST["public_candidate_ids"])

bundle = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
panel = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))


# --------------------------------------------------------------------------
# target
# --------------------------------------------------------------------------
def to_centered(q):
    q = np.atleast_2d(q)
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[:, 1:] = u[:, 1:] + WARP * np.sin(u[:, [0]] + PHASE)
    return c


def potential(q):
    c = to_centered(q)
    v = c[:, 0]
    x = c[:, 1:]
    return (0.5 * (v / SIGMA_V) ** 2 + 0.5 * (DIM - 1) * v
            + 0.5 * np.exp(-v) * np.sum(x ** 2, axis=1))


def grad_potential(q):
    q = np.atleast_2d(q)
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[:, 1:] = u[:, 1:] + WARP * np.sin(u[:, [0]] + PHASE)
    v = c[:, 0]
    x = c[:, 1:]
    gc = np.empty_like(c)
    gc[:, 0] = v / SIGMA_V ** 2 + 0.5 * (DIM - 1) - 0.5 * np.exp(-v) * np.sum(x ** 2, axis=1)
    gc[:, 1:] = np.exp(-v)[:, None] * x
    gu = gc.copy()
    gu[:, 0] = gc[:, 0] + WARP * np.sum(gc[:, 1:] * np.cos(u[:, [0]] + PHASE), axis=1)
    return gu @ MAT


def hamiltonian(q, p):
    return potential(q) + 0.5 * np.einsum("ni,ij,nj->n", p, GINV, p)


def funnel_residuals(q):
    c = to_centered(q)
    z = np.empty_like(c)
    z[..., 0] = c[..., 0] / SIGMA_V
    z[..., 1:] = np.exp(-0.5 * c[..., [0]]) * c[..., 1:]
    return z


# --------------------------------------------------------------------------
# diagnostics helpers
# --------------------------------------------------------------------------
def split_rhat(x):
    """x: [chains, draws]. Split-Rhat over half-chains."""
    x = np.asarray(x, dtype=float)
    n = x.shape[1] // 2
    s = np.concatenate([x[:, :n], x[:, n:2 * n]], axis=0)
    w = s.var(axis=1, ddof=1).mean()
    b = n * s.mean(axis=1).var(ddof=1)
    var_plus = (n - 1) / n * w + b / n
    return float(np.sqrt(var_plus / w)) if w > 0 else float("nan")


def ess_ips(x):
    """Initial-positive-sequence (Geyer) effective sample size. x: [chains, draws]."""
    x = np.asarray(x, dtype=float)
    m, n = x.shape
    xc = x - x.mean(axis=1, keepdims=True)
    f = np.fft.rfft(xc, n=2 * n, axis=1)
    acov = np.fft.irfft(f * np.conj(f), axis=1)[:, :n] / n  # biased autocovariances
    w = x.var(axis=1, ddof=1).mean()
    b_over_n = x.mean(axis=1).var(ddof=1) if m > 1 else 0.0
    var_plus = (n - 1) / n * w + b_over_n
    if var_plus <= 0:
        return float("nan")
    rho = 1.0 - (w - acov.mean(axis=0)) / var_plus
    rho[0] = 1.0
    total = 0.0
    k = 0
    while 2 * k + 1 < n:
        pair = rho[2 * k] + rho[2 * k + 1]
        if pair <= 0:
            break
        total += pair
        k += 1
    tau = max(-1.0 + 2.0 * total, 1.0 / np.log10(max(m * n, 10)))
    return float(min(m * n / tau, m * n * np.log10(max(m * n, 10))))


def linear(err, full, zero):
    if err <= full:
        return 1.0
    if err >= zero:
        return 0.0
    return float((zero - err) / (zero - full))


# --------------------------------------------------------------------------
# 1. candidate audit
# --------------------------------------------------------------------------
LADDER = bundle["step_size_ladder"]
PROBE_Q = bundle["probe_states"]
PROBE_P = bundle["probe_momenta"]
BASE = int(np.argmin(np.abs(LADDER - SCHED["step_size"])))
H_PROBE = hamiltonian(PROBE_Q, PROBE_P)

audit_rows = []
cand_info = {}
with np.errstate(all="ignore"):
    for ci, cid in enumerate(CAND_IDS):
        assert str(bundle["candidate_ids"][ci]) == cid and str(panel["candidate_ids"][ci]) == cid
        rmse_by_step = []
        for si in range(len(LADDER)):
            dh = hamiltonian(bundle["proposal_states"][ci, si], bundle["proposal_momenta"][ci, si]) - H_PROBE
            rmse_by_step.append(float(np.sqrt(np.mean(dh ** 2))))
        energy_rmse = rmse_by_step[BASE]
        slope = float(np.polyfit(np.log(LADDER), np.log(rmse_by_step), 1)[0])
        rev = (np.linalg.norm(bundle["reverse_states"][ci, BASE] - PROBE_Q, axis=1)
               + np.linalg.norm(bundle["reverse_momenta"][ci, BASE] + PROBE_P, axis=1))
        reverse_p95 = float(np.percentile(rev, 95))
        vin = bundle["volume_input"]
        vout = bundle["volume_output"][ci]
        design = np.hstack([vin, np.ones((vin.shape[0], 1))])
        coef = np.linalg.lstsq(design, vout, rcond=None)[0]
        a_local = coef[:-1].T
        sign, logdet = np.linalg.slogdet(a_local)
        logdet_abs = float(abs(logdet))
        acc = float(np.mean(panel["panel_accepted"][ci]))
        v = panel["panel_centered_samples"][ci][:, :, 0]
        pm, pv = float(v.mean()), float(v.var(ddof=1))
        pess, prhat = ess_ips(v), split_rhat(v)
        validity = (0.24 * linear(energy_rmse, 0.01, 0.18)
                    + 0.24 * linear(reverse_p95, 1e-8, 5e-3)
                    + 0.20 * linear(logdet_abs, 1e-5, 0.08)
                    + 0.16 * linear(abs(pv - SIGMA_V ** 2) / SIGMA_V ** 2, 0.08, 0.55)
                    + 0.16 * linear(abs(0.82 - acc), 0.25, 0.80))
        audit_rows.append(dict(candidate_id=cid, energy_rmse=energy_rmse, energy_slope=slope,
                               reverse_p95=reverse_p95, volume_logdet_abs=logdet_abs,
                               acceptance_rate=acc, panel_mean_v=pm, panel_var_v=pv,
                               panel_ess_v=pess, panel_rhat_v=prhat, validity_score=float(validity)))
        cand_info[cid] = dict(logdet=float(logdet), rmse_by_step=rmse_by_step)

AUDIT_COLS = ["candidate_id", "energy_rmse", "energy_slope", "reverse_p95", "volume_logdet_abs",
              "acceptance_rate", "panel_mean_v", "panel_var_v", "panel_ess_v", "panel_rhat_v",
              "validity_score"]
with open(os.path.join(OUT, "kernel_audit.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(AUDIT_COLS)
    for r in audit_rows:
        w.writerow([r[c] if c == "candidate_id" else repr(float(r[c])) for c in AUDIT_COLS])

sel_idx = int(np.argmax([r["validity_score"] for r in audit_rows]))
SEL = CAND_IDS[sel_idx]


# --------------------------------------------------------------------------
# 2. infer the transition map of the selected candidate
# --------------------------------------------------------------------------
def run_splitting(q, p, eps, n_steps, stages, ginv=GINV):
    """Apply `n_steps` repetitions of a stage list [('q'|'p', coef), ...] (drift/kick)."""
    q = np.array(q, dtype=float, copy=True)
    p = np.array(p, dtype=float, copy=True)
    for _ in range(n_steps):
        for kind, c in stages:
            if kind == "q":
                q = q + (c * eps) * (p @ ginv.T)
            else:
                p = p - (c * eps) * grad_potential(q)
    return q, p


def leapfrog_stages():
    return [("p", 0.5), ("q", 1.0), ("p", 0.5)]


def position_verlet_stages():
    return [("q", 0.5), ("p", 1.0), ("q", 0.5)]


def palindromic_stages(theta):
    """Drift-first palindromic composition with four kicks.

    q(a1) p(b1) q(a2) p(b2) q(a3) p(b2) q(a2) p(b1) q(a1), b1+b2 = 1/2, 2(a1+a2)+a3 = 1,
    so the map is symmetric (hence time reversible after momentum flip) and a
    composition of shears (hence volume preserving) for any theta.
    """
    a1, a2, b1 = theta
    a3 = 1.0 - 2.0 * (a1 + a2)
    b2 = 0.5 - b1
    return [("q", a1), ("p", b1), ("q", a2), ("p", b2), ("q", a3),
            ("p", b2), ("q", a2), ("p", b1), ("q", a1)]


def proposal_mismatch(ci, stages, steps=SCHED["integration_steps"], floor=2e-5):
    """Mean log distance between replayed and observed forward proposals (all ladder steps)."""
    total = 0.0
    with np.errstate(all="ignore"):
        for si, eps in enumerate(LADDER):
            q, p = run_splitting(PROBE_Q, PROBE_P, eps, steps, stages)
            dq = np.linalg.norm(q - bundle["proposal_states"][ci, si], axis=1)
            dp = np.linalg.norm(p - bundle["proposal_momenta"][ci, si], axis=1)
            if not (np.all(np.isfinite(dq)) and np.all(np.isfinite(dp))):
                return 1e9
            total += np.mean(np.log(dq + floor)) + np.mean(np.log(dp + floor))
    return float(total / (2 * len(LADDER)))


def nelder_mead(f, x0, step, iters):
    n = len(x0)
    pts = [np.array(x0, float)] + [np.array(x0, float) + step * np.eye(n)[i] for i in range(n)]
    vals = [f(x) for x in pts]
    for _ in range(iters):
        order = np.argsort(vals)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        cen = np.mean(pts[:-1], axis=0)
        xr = cen + (cen - pts[-1])
        fr = f(xr)
        if fr < vals[0]:
            xe = cen + 2.0 * (cen - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = cen + 0.5 * (pts[-1] - cen)
            fc = f(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                pts = [pts[0]] + [pts[0] + 0.5 * (x - pts[0]) for x in pts[1:]]
                vals = [vals[0]] + [f(x) for x in pts[1:]]
    i = int(np.argmin(vals))
    return pts[i], float(vals[i])


template_scores = {
    "leapfrog_kdk": proposal_mismatch(sel_idx, leapfrog_stages()),
    "position_verlet_dkd": proposal_mismatch(sel_idx, position_verlet_stages()),
}
# Seeds from a coarse exploration of the 3-parameter palindromic family.
fits = []
for seed in ([0.22305, 0.34689, -0.04673], [0.1872, 0.38698, -0.03961]):
    theta, score = nelder_mead(lambda t: proposal_mismatch(sel_idx, palindromic_stages(t)),
                               seed, 0.01, 120)
    fits.append((score, theta))
fit_score, THETA = min(fits, key=lambda s: s[0])
template_scores["palindromic_4kick_fit"] = fit_score
STAGES = palindromic_stages(THETA)


def replay_residual(ci, stages):
    out = []
    with np.errstate(all="ignore"):
        for si, eps in enumerate(LADDER):
            q, p = run_splitting(PROBE_Q, PROBE_P, eps, SCHED["integration_steps"], stages)
            dq = np.linalg.norm(q - bundle["proposal_states"][ci, si], axis=1)
            dp = np.linalg.norm(p - bundle["proposal_momenta"][ci, si], axis=1)
            out.append(dict(step_size=float(LADDER[si]), median_q=float(np.median(dq)),
                            median_p=float(np.median(dp)), p95_q=float(np.percentile(dq, 95)),
                            p95_p=float(np.percentile(dp, 95))))
    return out


# --------------------------------------------------------------------------
# 3. failure-mode labels from relational evidence against the selected kernel
# --------------------------------------------------------------------------
def classify():
    ref_q = bundle["proposal_states"][sel_idx]
    ref_p = bundle["proposal_momenta"][sel_idx]
    labels = {SEL: "valid_transition"}
    feats = {}
    rest = [c for c in CAND_IDS if c != SEL]
    for cid in rest:
        ci = CAND_IDS.index(cid)
        row = audit_rows[ci]
        dq = np.median(np.linalg.norm(bundle["proposal_states"][ci, BASE] - ref_q[BASE], axis=1))
        dp = np.median(np.linalg.norm(bundle["proposal_momenta"][ci, BASE] - ref_p[BASE], axis=1))
        pp = bundle["proposal_momenta"][ci, BASE]
        pr = ref_p[BASE]
        k = float((pp * pr).sum() / (pr * pr).sum())
        feats[cid] = dict(q_diff=float(dq), p_diff=float(dp), p_scale=k,
                          logdet=cand_info[cid]["logdet"], rmse=row["energy_rmse"],
                          reverse_p95=row["reverse_p95"], slope=row["energy_slope"])
    noise = 1e-3
    left = set(rest)

    def take(label, cid):
        labels[cid] = label
        left.discard(cid)

    # volume loss: positions replay the valid map, momenta are contracted, log-det far from 0
    for cid in sorted(left):
        f = feats[cid]
        if f["q_diff"] < noise and f["p_diff"] > 10 * noise and f["logdet"] < -0.08:
            take("volume_loss", cid)
            break
    # terminal imbalance: momenta replay the valid map, final position is displaced
    for cid in sorted(left):
        f = feats[cid]
        if f["p_diff"] < noise and f["q_diff"] > 10 * noise:
            take("terminal_imbalance", cid)
            break
    # coordinate mismatch: exactly reversible and volume preserving but wrong energy surface
    for cid in sorted(left):
        f = feats[cid]
        if f["reverse_p95"] < 1e-3 and abs(f["logdet"]) < 1e-3 and f["rmse"] > 0.18:
            take("coordinate_mismatch", cid)
            break
    # remaining: energy drift (energy error explodes with step size, volume not preserved)
    # versus delayed response (volume preserved, momentum tracks valid map but lags)
    for cid in sorted(left, key=lambda c: -feats[c]["rmse"]):
        take("energy_drift", cid)
        break
    for cid in sorted(left):
        take("delayed_response", cid)
    return labels, feats


FAILURE, FAILURE_FEATURES = classify()
with open(os.path.join(OUT, "failure_modes.json"), "w") as fh:
    json.dump({cid: FAILURE[cid] for cid in CAND_IDS}, fh, indent=2)


# --------------------------------------------------------------------------
# 4. replay of production and held-out streams
# --------------------------------------------------------------------------
def propose(q, p, eps, n_steps):
    with np.errstate(all="ignore"):
        return run_splitting(q, p, eps, n_steps, STAGES)


def run_chains(q_init, momenta, uniforms, eps, n_steps):
    n_chains, n_trans, _ = momenta.shape
    q = np.array(q_init, dtype=float, copy=True)
    acc_lat = np.empty((n_chains, n_trans, DIM))
    prop_lat = np.empty((n_chains, n_trans, DIM))
    delta_h = np.empty((n_chains, n_trans))
    accept_prob = np.empty((n_chains, n_trans))
    accepted = np.empty((n_chains, n_trans), dtype=bool)
    for t in range(n_trans):
        p0 = momenta[:, t, :]
        q_new, p_new = propose(q, p0, eps, n_steps)
        with np.errstate(all="ignore"):
            dh = hamiltonian(q_new, p_new) - hamiltonian(q, p0)
        dh = np.where(np.isfinite(dh), dh, np.inf)
        with np.errstate(all="ignore"):
            prob = np.minimum(1.0, np.exp(-dh))
        acc = uniforms[:, t] < prob
        q = np.where(acc[:, None], q_new, q)
        acc_lat[:, t] = q
        prop_lat[:, t] = q_new
        delta_h[:, t] = dh
        accept_prob[:, t] = prob
        accepted[:, t] = acc
    return acc_lat, prop_lat, delta_h, accept_prob, accepted


q_init = np.load(os.path.join(DATA, "initial_latent_states.npy"))
mom = np.load(os.path.join(DATA, "transition_momenta.npy"))
uni = np.load(os.path.join(DATA, "transition_uniforms.npy"))
assert mom.shape == (SCHED["n_chains"], SCHED["total_transitions"], DIM)
latent_all, prop_all, dh_all, ap_all, acc_all = run_chains(
    q_init, mom, uni, SCHED["step_size"], SCHED["integration_steps"])

WARM = SCHED["warmup_transitions"]
KEPT = SCHED["kept_transitions"]
NAUD = SCHED["audit_transitions"]
latent = latent_all[:, WARM:WARM + KEPT]
samples = to_centered(latent.reshape(-1, DIM)).reshape(latent.shape)
np.save(os.path.join(OUT, "latent_samples.npy"), latent)
np.save(os.path.join(OUT, "samples.npy"), samples)
np.savez(os.path.join(OUT, "transition_audit.npz"),
         accepted_latent=latent_all[:, :NAUD], proposal_latent=prop_all[:, :NAUD],
         delta_h=dh_all[:, :NAUD], accept_prob=ap_all[:, :NAUD],
         accepted=acc_all[:, :NAUD])

hq0 = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
hmom = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
huni = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
assert hmom.shape == (SCHED["holdout_chains"], SCHED["holdout_transitions"], DIM)
h_lat, h_prop, h_dh, h_ap, h_acc = run_chains(
    hq0, hmom, huni, SCHED["holdout_step_size"], SCHED["holdout_integration_steps"])
HNAUD = SCHED["holdout_audit_transitions"]
np.savez(os.path.join(OUT, "holdout_transition_audit.npz"),
         accepted_latent=h_lat[:, :HNAUD], proposal_latent=h_prop[:, :HNAUD],
         delta_h=h_dh[:, :HNAUD], accept_prob=h_ap[:, :HNAUD], accepted=h_acc[:, :HNAUD])
np.save(os.path.join(OUT, "holdout_terminal_states.npy"), h_lat[:, -1])

# --------------------------------------------------------------------------
# 5. diagnostics (kept, post-warmup window)
# --------------------------------------------------------------------------
dh_k = dh_all[:, WARM:WARM + KEPT]
acc_k = acc_all[:, WARM:WARM + KEPT]
# |delta_h| is undefined (inf) for non-finite proposals; summarise finite values only
dh_abs = np.abs(np.where(np.isfinite(dh_k), dh_k, np.nan))

with open(os.path.join(OUT, "energy_diagnostics.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["chain_id", "acceptance_rate", "mean_abs_delta_h", "p95_abs_delta_h", "max_abs_delta_h"])
    for c in range(SCHED["n_chains"]):
        a = dh_abs[c]
        w.writerow([c, repr(float(acc_k[c].mean())), repr(float(np.nanmean(a))),
                    repr(float(np.nanpercentile(a, 95))), repr(float(np.nanmax(a)))])

v = samples[:, :, 0]
r2 = np.sum(samples[:, :, 1:] ** 2, axis=2)
z = funnel_residuals(latent.reshape(-1, DIM))
z_mean = z.mean(axis=0)
z_var = z.var(axis=0, ddof=1)
diagnostics = {
    "mean_v": float(v.mean()),
    "var_v": float(v.var(ddof=1)),
    "mean_radius2": float(r2.mean()),
    "split_rhat_v": split_rhat(v),
    "ess_v": ess_ips(v),
    "split_rhat_radius2": split_rhat(r2),
    "ess_radius2": ess_ips(r2),
    "overall_acceptance_rate": float(acc_k.mean()),
    "chain_acceptance_rates": [float(x) for x in acc_k.mean(axis=1)],
    "mean_abs_delta_h": float(np.nanmean(dh_abs)),
    "p95_abs_delta_h": float(np.nanpercentile(dh_abs, 95)),
    "max_abs_delta_h": float(np.nanmax(dh_abs)),
    "latent_mean_abs_max": float(np.max(np.abs(z_mean))),
    "latent_var_abs_max": float(np.max(np.abs(z_var - 1.0))),
    "left_tail_prob_v_lt_minus5": float(np.mean(v < -5.0)),
    "right_tail_prob_v_gt_5": float(np.mean(v > 5.0)),
    "notes": {
        "window": "kept post-warmup transitions for all diagnostics",
        "latent_var_abs_max": "max_i |var(z_i) - 1| over standard funnel residuals z",
        "latent_mean_abs_max": "max_i |mean(z_i)| over standard funnel residuals z",
    },
}
with open(os.path.join(OUT, "diagnostics.json"), "w") as fh:
    json.dump(diagnostics, fh, indent=2)

# funnel profile on the exact bin grid
bins = []
with open(os.path.join(DATA, "profile_bins.csv")) as fh:
    for row in csv.DictReader(fh):
        bins.append((int(row["bin_id"]), float(row["v_left"]), float(row["v_right"])))
v_flat = v.ravel()
r2_flat = r2.ravel()
profile = []
with open(os.path.join(OUT, "funnel_profile.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["bin_id", "v_left", "v_right", "count", "fraction", "mean_v", "mean_radius2",
                "expected_radius2"])
    for i, (bid, lo, hi) in enumerate(bins):
        last = i == len(bins) - 1
        m = (v_flat >= lo) & ((v_flat <= hi) if last else (v_flat < hi))
        cnt = int(m.sum())
        if cnt:
            mv, mr, er = (float(v_flat[m].mean()), float(r2_flat[m].mean()),
                          float((DIM - 1) * np.mean(np.exp(v_flat[m]))))
        else:
            mv = mr = er = float("nan")
        profile.append((bid, lo, hi, cnt, mv, mr, er))
        w.writerow([bid, lo, hi, cnt, repr(cnt / v_flat.size),
                    repr(mv), repr(mr), repr(er)])

# --------------------------------------------------------------------------
# selected kernel record
# --------------------------------------------------------------------------
sel_row = audit_rows[sel_idx]
with open(os.path.join(OUT, "selected_kernel.json"), "w") as fh:
    json.dump({
        "selected_candidate_id": SEL,
        "candidate_id": SEL,
        "failure_mode": FAILURE[SEL],
        "validity_score": sel_row["validity_score"],
        "inferred_transition": {
            "family": "palindromic drift-first splitting, 4 kicks / 5 drifts per step, mass-metric drift",
            "stage_template": "q(a1) p(b1) q(a2) p(b2) q(a3) p(b2) q(a2) p(b1) q(a1)",
            "a1": float(THETA[0]), "a2": float(THETA[1]), "b1": float(THETA[2]),
            "a3": float(1 - 2 * (THETA[0] + THETA[1])), "b2": float(0.5 - THETA[2]),
            "stages": [[k, float(c)] for k, c in STAGES],
            "momentum_flip_reversible": True,
            "volume_preserving": True,
            "fit_objective_mean_log_distance": template_scores,
            "proposal_replay_residual_by_step": replay_residual(sel_idx, STAGES),
            "leapfrog_replay_residual_by_step": replay_residual(sel_idx, leapfrog_stages()),
        },
        "production_schedule": {"step_size": SCHED["step_size"],
                                "integration_steps": SCHED["integration_steps"],
                                "transitions": SCHED["total_transitions"]},
        "holdout_schedule": {"step_size": SCHED["holdout_step_size"],
                             "integration_steps": SCHED["holdout_integration_steps"],
                             "transitions": SCHED["holdout_transitions"]},
        "failure_evidence": FAILURE_FEATURES,
    }, fh, indent=2)

# --------------------------------------------------------------------------
# figure
# --------------------------------------------------------------------------
BLUE, ORANGE, GREY = "#2a6fbb", "#d9762b", "#8a8f98"
fig, axes = plt.subplots(2, 2, figsize=(12, 8.5), constrained_layout=True)

ax = axes[0, 0]
scores = [r["validity_score"] for r in audit_rows]
colors = [BLUE if cid == SEL else GREY for cid in CAND_IDS]
ax.bar(range(len(CAND_IDS)), scores, color=colors)
ax.set_xticks(range(len(CAND_IDS)))
ax.set_xticklabels([f"{c[-2:]}\n{FAILURE[c].replace('_', chr(10))}" for c in CAND_IDS], fontsize=7)
ax.set_ylabel("validity score")
ax.set_title("Candidate audit (selected: %s)" % SEL)
ax.set_ylim(0, 1.05)

ax = axes[0, 1]
for c in range(v.shape[0]):
    ax.plot(v[c], lw=0.6, alpha=0.8, label=f"chain {c}")
ax.set_xlabel("kept transition")
ax.set_ylabel("v")
ax.set_title("Funnel neck coordinate v, production chains")
ax.legend(fontsize=7, ncol=2, frameon=False)

ax = axes[1, 0]
grid = np.linspace(-9, 9, 400)
ax.hist(v_flat, bins=60, density=True, color=BLUE, alpha=0.6, label="kept samples")
ax.plot(grid, np.exp(-0.5 * (grid / SIGMA_V) ** 2) / (SIGMA_V * np.sqrt(2 * np.pi)),
        color=ORANGE, lw=2, label=f"N(0, {SIGMA_V:g}²)")
ax.set_xlabel("v")
ax.set_ylabel("density")
ax.set_title("Marginal of v vs target")
ax.legend(frameon=False, fontsize=8)

ax = axes[1, 1]
pop = [p for p in profile if p[3] > 0]
xs = [p[4] for p in pop]
ax.plot(xs, [p[5] for p in pop], "o-", color=BLUE, label="mean radius²")
ax.plot(xs, [p[6] for p in pop], "s--", color=ORANGE, label="expected (D-1)·E[e^v]")
ax.set_yscale("log")
ax.set_xlabel("mean v in bin")
ax.set_ylabel("radius² of x")
ax.set_title("Funnel profile")
ax.legend(frameon=False, fontsize=8)

fig.savefig(os.path.join(OUT, "overview.png"), dpi=140)
plt.close(fig)

print("selected", SEL, "theta", THETA, "fit score", fit_score)
print(json.dumps({k: v for k, v in diagnostics.items() if k != "notes"}, indent=1))
