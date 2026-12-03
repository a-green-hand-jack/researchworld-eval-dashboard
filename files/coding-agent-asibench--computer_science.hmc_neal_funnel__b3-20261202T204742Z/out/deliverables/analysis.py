#!/usr/bin/env python
"""Transition-kernel forensic analysis.

Pipeline
  1. Audit the six anonymous candidate kernels (energy, reversibility, volume, panel chains).
  2. Label failure modes by comparing every candidate with the replay of the selected valid map.
  3. Infer the selected map's integrator (symmetric splitting scheme) from its observed proposals.
  4. Replay the production and held-out transition streams with that map.
  5. Write samples, audits, diagnostics, profile table and overview figure under results/.

Run:  python analysis.py   (from the workspace root)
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

MANIFEST = json.load(open(os.path.join(DATA, "target_manifest.json")))
SCHED = json.load(open(os.path.join(DATA, "transition_schedule.json")))

# ----------------------------------------------------------------------------
# target definition
# ----------------------------------------------------------------------------
CHART = MANIFEST["sampler_chart"]
MAT = np.array(CHART["matrix"], float)
SHIFT = np.array(CHART["shift"], float)
WARP = float(CHART["warp_strength"])
PHASE = np.array(CHART["warp_phase"], float)
GINV = np.array(MANIFEST["kinetic_metric"]["inverse_mass_matrix"], float)
SIGMA_V = float(MANIFEST["sigma_v"])
DIM = int(MANIFEST["dimension"])
IDS = list(MANIFEST["public_candidate_ids"])


def to_u(q):
    return (np.atleast_2d(q) - SHIFT) @ MAT.T


def to_centered(q):
    u = to_u(q)
    c = u.copy()
    c[:, 1:] = u[:, 1:] + WARP * np.sin(u[:, [0]] + PHASE)
    return c


def potential(q):
    c = to_centered(q)
    v, x = c[:, 0], c[:, 1:]
    return 0.5 * (v / SIGMA_V) ** 2 + 0.5 * (DIM - 1) * v + 0.5 * np.exp(-v) * (x ** 2).sum(1)


def grad_potential(q):
    q = np.atleast_2d(q)
    u = to_u(q)
    c = u.copy()
    c[:, 1:] = u[:, 1:] + WARP * np.sin(u[:, [0]] + PHASE)
    v, x = c[:, 0], c[:, 1:]
    e = np.exp(-v)
    gc = np.empty_like(c)
    gc[:, 0] = v / SIGMA_V ** 2 + 0.5 * (DIM - 1) - 0.5 * e * (x ** 2).sum(1)
    gc[:, 1:] = e[:, None] * x
    gu = gc.copy()
    gu[:, 0] = gc[:, 0] + WARP * (gc[:, 1:] * np.cos(u[:, [0]] + PHASE)).sum(1)
    return gu @ MAT


def kinetic(p):
    p = np.atleast_2d(p)
    return 0.5 * np.einsum("ni,ij,nj->n", p, GINV, p)


def hamiltonian(q, p):
    return potential(q) + kinetic(p)


def latent_residuals(centered):
    """Standard funnel residuals z from centered coordinates."""
    v = centered[..., 0]
    z = np.empty_like(centered)
    z[..., 0] = v / SIGMA_V
    z[..., 1:] = np.exp(-v / 2)[..., None] * centered[..., 1:]
    return z


# ----------------------------------------------------------------------------
# diagnostics helpers
# ----------------------------------------------------------------------------
def split_chains(x):
    x = np.asarray(x, float)
    n = x.shape[1] // 2
    return np.concatenate([x[:, :n], x[:, x.shape[1] - n:]], axis=0)


def split_rhat(x):
    s = split_chains(x)
    m, n = s.shape
    w = s.var(axis=1, ddof=1).mean()
    b = n * s.mean(axis=1).var(ddof=1)
    var_plus = (n - 1) / n * w + b / n
    return float(np.sqrt(var_plus / w))


def ess_ips(x):
    """Initial-positive-sequence (Geyer) ESS over multiple chains (Stan-style pooling)."""
    x = np.asarray(x, float)
    m, n = x.shape
    xc = x - x.mean(axis=1, keepdims=True)
    f = np.fft.rfft(xc, 2 * n, axis=1)
    acov = np.fft.irfft(f * np.conj(f), axis=1)[:, :n] / n * (n / (n - 1))
    acov_mean = acov.mean(axis=0)
    w = acov[:, 0].mean()
    b = n * x.mean(axis=1).var(ddof=1) if m > 1 else 0.0
    var_plus = (n - 1) / n * w + b / n
    if var_plus <= 0:
        return float(m * n)
    rho = 1.0 - (w - acov_mean) / var_plus
    rho[0] = 1.0
    tau = -1.0
    prev = np.inf
    for t in range(0, n - 1, 2):
        pair = rho[t] + rho[t + 1]
        if pair < 0:
            break
        pair = min(pair, prev)  # monotone sequence
        prev = pair
        tau += 2.0 * pair
    tau = max(tau, 1.0 / np.log10(m * n) if m * n > 10 else 1.0)
    return float(min(m * n / tau, m * n * np.log10(m * n)))


def linear(err, full, zero):
    if err <= full:
        return 1.0
    if err >= zero:
        return 0.0
    return float((zero - err) / (zero - full))


# ----------------------------------------------------------------------------
# candidate audit
# ----------------------------------------------------------------------------
bundle = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
panel = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))
cand_ids = [str(c) for c in bundle["candidate_ids"]]
assert cand_ids == IDS
ladder = bundle["step_size_ladder"]
q_probe, p_probe = bundle["probe_states"], bundle["probe_momenta"]
Qp, Pp = bundle["proposal_states"], bundle["proposal_momenta"]
Qr, Pr = bundle["reverse_states"], bundle["reverse_momenta"]
base = int(np.argmin(np.abs(ladder - SCHED["step_size"])))
H0 = hamiltonian(q_probe, p_probe)

rows = []
for ci, cid in enumerate(cand_ids):
    rmse_by_step = np.array([
        np.sqrt(np.mean((hamiltonian(Qp[ci, s], Pp[ci, s]) - H0) ** 2)) for s in range(len(ladder))
    ])
    slope = float(np.polyfit(np.log(ladder), np.log(rmse_by_step), 1)[0])
    rev = (np.linalg.norm(Qr[ci, base] - q_probe, axis=1)
           + np.linalg.norm(Pr[ci, base] + p_probe, axis=1))
    reverse_p95 = float(np.percentile(rev, 95))
    vin, vout = bundle["volume_input"], bundle["volume_output"][ci]
    X = np.c_[vin, np.ones(len(vin))]
    coef, *_ = np.linalg.lstsq(X, vout, rcond=None)
    sign, logdet = np.linalg.slogdet(coef[:-1].T)
    vol = float(abs(logdet))
    acc = panel["panel_accepted"][ci]
    v = panel["panel_centered_samples"][ci][:, :, 0]
    pm, pv = float(v.mean()), float(v.var(ddof=1))
    row = dict(
        candidate_id=cid, energy_rmse=float(rmse_by_step[base]), energy_slope=slope,
        reverse_p95=reverse_p95, volume_logdet_abs=vol, acceptance_rate=float(acc.mean()),
        panel_mean_v=pm, panel_var_v=pv, panel_ess_v=ess_ips(v), panel_rhat_v=split_rhat(v),
    )
    row["validity_score"] = float(
        0.24 * linear(row["energy_rmse"], 0.01, 0.18)
        + 0.24 * linear(row["reverse_p95"], 1e-8, 5e-3)
        + 0.20 * linear(row["volume_logdet_abs"], 1e-5, 0.08)
        + 0.16 * linear(abs(pv - SIGMA_V ** 2) / SIGMA_V ** 2, 0.08, 0.55)
        + 0.16 * linear(abs(0.82 - row["acceptance_rate"]), 0.25, 0.80)
    )
    rows.append(row)

cols = MANIFEST["audit_columns"]
with open(os.path.join(OUT, "kernel_audit.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] if c == "candidate_id" else repr(float(r[c])) for c in cols])

sel_idx = int(np.argmax([r["validity_score"] for r in rows]))
sel_id = cand_ids[sel_idx]


# ----------------------------------------------------------------------------
# integrator inference
# ----------------------------------------------------------------------------
def splitting(q, p, eps, steps, scheme):
    """Apply `steps` repetitions of a splitting scheme [(kind, coef), ...]; K=kick, D=drift."""
    q = np.array(q, float)
    p = np.array(p, float)
    for _ in range(steps):
        for kind, coef in scheme:
            if kind == "K":
                p = p - coef * eps * grad_potential(q)
            else:
                q = q + coef * eps * (p @ GINV)
    return q, p


def scheme_leapfrog():
    return [("K", .5), ("D", 1.0), ("K", .5)]


def scheme_position_verlet():
    return [("D", .5), ("K", 1.0), ("D", .5)]


def scheme_two_param(a, b):
    """Symmetric 3-kick / 3-drift scheme  K(a) D(b) K(1/2-a) D(1-2b) K(1/2-a) D(b) K(a)."""
    return [("K", a), ("D", b), ("K", .5 - a), ("D", 1 - 2 * b), ("K", .5 - a), ("D", b), ("K", a)]


L_STEPS = int(SCHED["integration_steps"])


def trimmed_loss(scheme, cid_idx, rungs=(1, 2, 3), keep=0.85):
    """Scale-free robust mismatch between replay and the observed proposal arrays."""
    total = 0.0
    with np.errstate(all="ignore"):
        for s in rungs:
            q, p = splitting(q_probe, p_probe, ladder[s], L_STEPS, scheme)
            e = np.concatenate([np.abs(q - Qp[cid_idx, s]).max(1), np.abs(p - Pp[cid_idx, s]).max(1)])
            e = np.where(np.isfinite(e), e, 1e6)
            e = np.sort(e)[: int(keep * len(e))]
            total += np.mean(e ** 2) / ladder[s] ** 6
    return float(total)


def nelder_mead(f, x0, step, iters=150):
    n = len(x0)
    pts = [np.array(x0, float)] + [np.array(x0, float) + step * np.eye(n)[i] for i in range(n)]
    fs = [f(p) for p in pts]
    for _ in range(iters):
        o = np.argsort(fs)
        pts = [pts[i] for i in o]
        fs = [fs[i] for i in o]
        c = np.mean(pts[:-1], 0)
        xr = c + (c - pts[-1])
        fr = f(xr)
        if fr < fs[0]:
            xe = c + 2 * (c - pts[-1])
            fe = f(xe)
            pts[-1], fs[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < fs[-2]:
            pts[-1], fs[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c)
            fc = f(xc)
            if fc < fs[-1]:
                pts[-1], fs[-1] = xc, fc
            else:
                pts = [pts[0]] + [pts[0] + .5 * (p - pts[0]) for p in pts[1:]]
                fs = [fs[0]] + [f(p) for p in pts[1:]]
    i = int(np.argmin(fs))
    return pts[i], fs[i]


baselines = {
    "leapfrog_kdk": trimmed_loss(scheme_leapfrog(), sel_idx),
    "position_verlet_dkd": trimmed_loss(scheme_position_verlet(), sel_idx),
}
grid = []
for a in np.arange(-0.06, 0.0401, 0.01):
    for b in np.arange(0.50, 0.6501, 0.01):
        grid.append((trimmed_loss(scheme_two_param(a, b), sel_idx), a, b))
grid.sort()
(best_xy, best_loss) = nelder_mead(
    lambda x: trimmed_loss(scheme_two_param(x[0], x[1]), sel_idx), [grid[0][1], grid[0][2]], 0.005, 200)


def stacked_replay(x):
    """Replay all ladder rungs; rows = (rung, probe), columns = (q, p)."""
    out = []
    with np.errstate(all="ignore"):
        for s in range(len(ladder)):
            q, p = splitting(q_probe, p_probe, ladder[s], L_STEPS, scheme_two_param(*x))
            out.append(np.concatenate([q, p], axis=1))
    return np.array(out)


def gauss_newton_refine(x0, cid_idx, iters=8, h=1e-6, outlier=3e-3):
    """Least-squares polish of the scheme parameters on all rungs, dropping stiff/outlier probes."""
    obs = np.concatenate([Qp[cid_idx], Pp[cid_idx]], axis=2)
    x = np.array(x0, float)
    for _ in range(iters):
        f0 = stacked_replay(x)
        r = obs - f0
        keep = np.isfinite(r).all(2) & (np.abs(r).max(2) < outlier)
        J = np.stack([(stacked_replay(x + h * np.eye(2)[i]) - f0) / h for i in range(2)], -1)
        x = x + np.linalg.lstsq(J[keep].reshape(-1, 2), r[keep].reshape(-1), rcond=None)[0]
    return x


best_xy = gauss_newton_refine(best_xy, sel_idx)
best_loss = trimmed_loss(scheme_two_param(*best_xy), sel_idx)
A_FIT, B_FIT = float(best_xy[0]), float(best_xy[1])
SCHEME = scheme_two_param(A_FIT, B_FIT)

# ----------------------------------------------------------------------------
# failure-mode labelling from the evidence
# ----------------------------------------------------------------------------
def replay_mismatch(ci):
    """Median max-abs mismatch (positions, momenta) vs the inferred valid map at the base rung."""
    with np.errstate(all="ignore"):
        q, p = splitting(q_probe, p_probe, ladder[base], L_STEPS, SCHEME)
    eq = np.median(np.abs(q - Qp[ci, base]).max(1))
    ep = np.median(np.abs(p - Pp[ci, base]).max(1))
    return float(eq), float(ep)


MATCH_TOL = 2e-3
REV_TOL = 5e-3
VOL_TOL = 0.08
modes = {}
mismatch = {}
for ci, cid in enumerate(cand_ids):
    r = rows[ci]
    eq, ep = replay_mismatch(ci)
    mismatch[cid] = dict(position=eq, momentum=ep)
    q_ok, p_ok = eq < MATCH_TOL, ep < MATCH_TOL
    rev_ok = r["reverse_p95"] < REV_TOL
    vol_ok = r["volume_logdet_abs"] < VOL_TOL
    if q_ok and p_ok and rev_ok and vol_ok:
        modes[cid] = "valid_transition"
    elif q_ok and not p_ok:
        modes[cid] = "volume_loss"          # same trajectory, momentum rescaled -> volume not preserved
    elif not vol_ok:
        modes[cid] = "coordinate_mismatch"  # wrong chart: Jacobian/volume and trajectory both off
    elif rev_ok:
        modes[cid] = "energy_drift"         # reversible, volume-preserving, but Hamiltonian not conserved
    elif p_ok and not q_ok:
        modes[cid] = "terminal_imbalance"   # momentum right, terminal position shifted (unbalanced last drift)
    else:
        modes[cid] = "delayed_response"     # non-reversible, stale-force-like response
json.dump(modes, open(os.path.join(OUT, "failure_modes.json"), "w"), indent=2)
assert modes[sel_id] == "valid_transition"

json.dump(
    dict(
        selected_candidate_id=sel_id,
        candidate_id=sel_id,
        failure_mode="valid_transition",
        validity_score=rows[sel_idx]["validity_score"],
        inferred_map=dict(
            family="symmetric_splitting_3kick_3drift",
            scheme="K(a) D(b) K(1/2-a) D(1-2b) K(1/2-a) D(b) K(a)",
            a=A_FIT, b=B_FIT, fit_loss=best_loss,
            baseline_losses=baselines,
            integration_steps=L_STEPS, step_size=SCHED["step_size"],
            holdout_step_size=SCHED["holdout_step_size"],
            holdout_integration_steps=SCHED["holdout_integration_steps"],
            note="parameters fitted (coarse grid, Nelder-Mead on a trimmed loss, then Gauss-Newton least squares) to the selected candidate's proposal arrays "
                 "over the step-size ladder; plain leapfrog / position-Verlet fit far worse",
        ),
        replay_mismatch_vs_candidates=mismatch,
    ),
    open(os.path.join(OUT, "selected_kernel.json"), "w"), indent=2)


# ----------------------------------------------------------------------------
# deterministic transition replay
# ----------------------------------------------------------------------------
def run_chains(q_init, momenta, uniforms, eps, steps):
    n_chains, n_trans, _ = momenta.shape
    q = np.array(q_init, float)
    latent = np.empty((n_chains, n_trans, DIM))
    proposal = np.empty_like(latent)
    dh = np.empty((n_chains, n_trans))
    ap = np.empty((n_chains, n_trans))
    acc = np.zeros((n_chains, n_trans), bool)
    for t in range(n_trans):
        p0 = momenta[:, t]
        with np.errstate(all="ignore"):
            qn, pn = splitting(q, p0, eps, steps, SCHEME)
            d = hamiltonian(qn, pn) - hamiltonian(q, p0)
            d = np.where(np.isfinite(d), d, np.inf)
            prob = np.minimum(1.0, np.exp(-d))
        a = uniforms[:, t] < prob
        q = np.where(a[:, None], qn, q)
        latent[:, t], proposal[:, t], dh[:, t], ap[:, t], acc[:, t] = q, qn, d, prob, a
    return latent, proposal, dh, ap, acc


q_init = np.load(os.path.join(DATA, "initial_latent_states.npy"))
mom = np.load(os.path.join(DATA, "transition_momenta.npy"))
uni = np.load(os.path.join(DATA, "transition_uniforms.npy"))
latent, proposal, dH, aprob, accepted = run_chains(q_init, mom, uni, SCHED["step_size"], SCHED["integration_steps"])
W, NA = SCHED["warmup_transitions"], SCHED["audit_transitions"]
assert latent.shape[1] == SCHED["total_transitions"]

kept_latent = latent[:, W:]
np.save(os.path.join(OUT, "latent_samples.npy"), kept_latent)
samples = to_centered(kept_latent.reshape(-1, DIM)).reshape(kept_latent.shape)
np.save(os.path.join(OUT, "samples.npy"), samples)
np.savez(os.path.join(OUT, "transition_audit.npz"),
         accepted_latent=latent[:, :NA], proposal_latent=proposal[:, :NA], delta_h=dH[:, :NA],
         accept_prob=aprob[:, :NA], accepted=accepted[:, :NA])

# held-out stream
hq = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
hm = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
hu = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
hl, hp, hd, ha, hacc = run_chains(hq, hm[:, :SCHED["holdout_transitions"]], hu[:, :SCHED["holdout_transitions"]],
                                  SCHED["holdout_step_size"], SCHED["holdout_integration_steps"])
HA = SCHED["holdout_audit_transitions"]
np.savez(os.path.join(OUT, "holdout_transition_audit.npz"),
         accepted_latent=hl[:, :HA], proposal_latent=hp[:, :HA], delta_h=hd[:, :HA],
         accept_prob=ha[:, :HA], accepted=hacc[:, :HA])
np.save(os.path.join(OUT, "holdout_terminal_states.npy"), hl[:, -1])

# ----------------------------------------------------------------------------
# production diagnostics (post-warmup transitions)
# ----------------------------------------------------------------------------
k_dh = np.abs(dH[:, W:])
k_acc = accepted[:, W:].astype(float)
with open(os.path.join(OUT, "energy_diagnostics.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["chain_id", "acceptance_rate", "mean_abs_delta_h", "p95_abs_delta_h", "max_abs_delta_h"])
    for c in range(k_dh.shape[0]):
        w.writerow([c, repr(float(k_acc[c].mean())), repr(float(k_dh[c].mean())),
                    repr(float(np.percentile(k_dh[c], 95))), repr(float(k_dh[c].max()))])

v = samples[..., 0]
r2 = (samples[..., 1:] ** 2).sum(-1)
z = latent_residuals(samples).reshape(-1, DIM)
diag = dict(
    mean_v=float(v.mean()), var_v=float(v.var(ddof=1)), mean_radius2=float(r2.mean()),
    split_rhat_v=split_rhat(v), ess_v=ess_ips(v),
    split_rhat_radius2=split_rhat(r2), ess_radius2=ess_ips(r2),
    overall_acceptance_rate=float(k_acc.mean()),
    chain_acceptance_rates=[float(x) for x in k_acc.mean(1)],
    mean_abs_delta_h=float(k_dh.mean()), p95_abs_delta_h=float(np.percentile(k_dh, 95)),
    max_abs_delta_h=float(k_dh.max()),
    latent_mean_abs_max=float(np.abs(z.mean(0)).max()),
    latent_var_abs_max=float(np.abs(z.var(0, ddof=1)).max()),
    left_tail_prob_v_lt_minus5=float((v < -5).mean()), right_tail_prob_v_gt_5=float((v > 5).mean()),
    acceptance_and_energy_window="post-warmup (kept) transitions",
)
json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=2)

# funnel profile
bins = list(csv.DictReader(open(os.path.join(DATA, "profile_bins.csv"))))
vf, r2f = v.ravel(), r2.ravel()
prof = []
for i, b in enumerate(bins):
    lo, hi = float(b["v_left"]), float(b["v_right"])
    m = (vf >= lo) & ((vf < hi) | ((i == len(bins) - 1) & (vf <= hi)))
    n = int(m.sum())
    prof.append(dict(
        bin_id=int(b["bin_id"]), v_left=lo, v_right=hi, count=n, fraction=n / vf.size,
        mean_v=float(vf[m].mean()) if n else float("nan"),
        mean_radius2=float(r2f[m].mean()) if n else float("nan"),
        expected_radius2=float((DIM - 1) * np.exp(vf[m]).mean()) if n else float("nan")))
with open(os.path.join(OUT, "funnel_profile.csv"), "w", newline="") as fh:
    cols_p = ["bin_id", "v_left", "v_right", "count", "fraction", "mean_v", "mean_radius2", "expected_radius2"]
    w = csv.writer(fh)
    w.writerow(cols_p)
    for r in prof:
        w.writerow([r[c] for c in cols_p])

# ----------------------------------------------------------------------------
# overview figure
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
colors = ["#4477aa", "#ee6677", "#228833", "#ccbb44"]
for c in range(v.shape[0]):
    ax[0, 0].plot(v[c], lw=0.6, color=colors[c % 4], label=f"chain {c}")
ax[0, 0].set(title="Trace of v (kept samples)", xlabel="kept transition", ylabel="v")
ax[0, 0].legend(frameon=False, ncol=2, fontsize=8)

xs = np.linspace(-9, 9, 400)
ax[0, 1].hist(vf, bins=60, density=True, color="#4477aa", alpha=0.7, label="samples")
ax[0, 1].plot(xs, np.exp(-0.5 * (xs / SIGMA_V) ** 2) / (SIGMA_V * np.sqrt(2 * np.pi)), color="k", lw=1.5,
              label=r"N(0, $\sigma_v^2$)")
ax[0, 1].set(title="Marginal of v", xlabel="v", ylabel="density")
ax[0, 1].legend(frameon=False)

pop = [r for r in prof if r["count"]]
ax[1, 0].plot([r["mean_v"] for r in pop], [r["mean_radius2"] for r in pop], "o-", color="#4477aa",
              label="observed")
ax[1, 0].plot([r["mean_v"] for r in pop], [r["expected_radius2"] for r in pop], "s--", color="#ee6677",
              label=r"$(d-1)\,E[e^v]$")
ax[1, 0].set(yscale="log", title="Funnel profile: radius$^2$ by v-bin", xlabel="mean v in bin",
             ylabel="mean radius$^2$")
ax[1, 0].legend(frameon=False)

sc = [r["validity_score"] for r in rows]
bars = ax[1, 1].bar(range(len(IDS)), sc, color=["#228833" if i == sel_idx else "#999999" for i in range(len(IDS))])
ax[1, 1].set_xticks(range(len(IDS)))
ax[1, 1].set_xticklabels([f"{i[-2:]}\n{modes[i].replace('_', chr(10))}" for i in IDS], fontsize=7)
ax[1, 1].set(title="Candidate validity score (selected in green)", ylim=(0, 1.05), ylabel="score")
fig.savefig(os.path.join(OUT, "overview.png"), dpi=130)
print("selected", sel_id, "a,b =", A_FIT, B_FIT)
print(json.dumps(modes))
