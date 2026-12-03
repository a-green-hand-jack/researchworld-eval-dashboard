#!/usr/bin/env python
"""Transition-kernel forensic audit: candidate audit, kernel inference, production and held-out replay."""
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

M = json.load(open(os.path.join(DATA, "target_manifest.json")))
S = json.load(open(os.path.join(DATA, "transition_schedule.json")))
CH = M["sampler_chart"]
MAT = np.array(CH["matrix"])
SHIFT = np.array(CH["shift"])
WS = CH["warp_strength"]
PHASE = np.array(CH["warp_phase"])
GINV = np.array(M["kinetic_metric"]["inverse_mass_matrix"])
SV = M["sigma_v"]
D = M["dimension"]
LABELS = ["valid_transition", "energy_drift", "terminal_imbalance",
          "delayed_response", "coordinate_mismatch", "volume_loss"]


# ----------------------------------------------------------------- target
def to_centered(q):
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PHASE)
    return c


def potential(q):
    c = to_centered(q)
    v, x = c[..., 0], c[..., 1:]
    return 0.5 * (v / SV) ** 2 + 0.5 * (D - 1) * v + 0.5 * np.exp(-v) * (x ** 2).sum(-1)


def grad_potential(q):
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PHASE)
    v, x = c[..., 0], c[..., 1:]
    e = np.exp(-v)
    gc = np.empty_like(c)
    gc[..., 0] = v / SV ** 2 + 0.5 * (D - 1) - 0.5 * e * (x ** 2).sum(-1)
    gc[..., 1:] = e[..., None] * x
    gu = gc.copy()
    gu[..., 0] = gc[..., 0] + WS * (gc[..., 1:] * np.cos(u[..., :1] + PHASE)).sum(-1)
    return gu @ MAT


def kinetic(p):
    return 0.5 * np.einsum("...i,ij,...j->...", p, GINV, p)


def hamiltonian(q, p):
    return potential(q) + kinetic(p)


def latent_z(c):
    z = np.empty_like(c)
    z[..., 0] = c[..., 0] / SV
    z[..., 1:] = np.exp(-c[..., :1] / 2) * c[..., 1:]
    return z


# ------------------------------------------------------------ integrators
def integrate(q, p, eps, n, scheme):
    """Reversible volume-preserving splitting integrators with kinetic metric GINV."""
    with np.errstate(all="ignore"):
        if scheme == "dkd":  # position Verlet: half drift, full kick, half drift
            for _ in range(n):
                q = q + 0.5 * eps * (p @ GINV)
                p = p - eps * grad_potential(q)
                q = q + 0.5 * eps * (p @ GINV)
        elif scheme == "kdk":  # velocity Verlet
            p = p - 0.5 * eps * grad_potential(q)
            for i in range(n):
                q = q + eps * (p @ GINV)
                if i < n - 1:
                    p = p - eps * grad_potential(q)
            p = p - 0.5 * eps * grad_potential(q)
        else:
            raise ValueError(scheme)
    return q, p


# ------------------------------------------------------------ diagnostics
def split_chains(x):
    n = x.shape[1] // 2
    return np.concatenate([x[:, :n], x[:, n:2 * n]], axis=0)


def split_rhat(x):
    y = split_chains(np.asarray(x, float))
    n = y.shape[1]
    w = y.var(axis=1, ddof=1).mean()
    b = n * y.mean(axis=1).var(ddof=1)
    if w <= 0:
        return float("nan")
    return float(np.sqrt(((n - 1) / n * w + b / n) / w))


def ess(x):
    """Multi-chain ESS on split chains with Geyer's initial positive sequence."""
    y = split_chains(np.asarray(x, float))
    m, n = y.shape
    yc = y - y.mean(axis=1, keepdims=True)
    f = np.fft.rfft(yc, 2 * n, axis=1)
    acov = np.fft.irfft(f * np.conj(f), axis=1)[:, :n] / n
    acov = acov * n / (n - 1)  # unbiased-style scaling consistent with ddof=1 variance
    w = acov[:, 0].mean()
    b = n * y.mean(axis=1).var(ddof=1)
    var_plus = (n - 1) / n * w + b / n
    if var_plus <= 0:
        return float("nan")
    rho = 1 - (w - acov.mean(axis=0)) / var_plus
    rho[0] = 1.0
    tau = -1.0
    last = np.inf
    for t in range(0, n - 1, 2):
        pair = rho[t] + rho[t + 1]
        if pair < 0:
            break
        pair = min(pair, last)  # initial monotone sequence
        last = pair
        tau += 2 * pair
    tau = max(tau, 1.0 / np.log10(m * n) if m * n > 10 else 1.0)
    return float(min(m * n / tau, m * n * np.log10(m * n)))


def linear(err, full, zero):
    if err <= full:
        return 1.0
    if err >= zero:
        return 0.0
    return float((zero - err) / (zero - full))


# ------------------------------------------------------- candidate audit
def candidate_audit():
    b = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
    pn = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))
    ids = [str(s) for s in b["candidate_ids"]]
    assert ids == [str(s) for s in pn["candidate_ids"]] == M["public_candidate_ids"]
    lad = b["step_size_ladder"]
    probe_q, probe_p = b["probe_states"], b["probe_momenta"]
    base = int(np.argmin(np.abs(lad - S["step_size"])))
    h0 = hamiltonian(probe_q, probe_p)
    rows = []
    for ci, cid in enumerate(ids):
        rmse = []
        for si in range(len(lad)):
            dh = hamiltonian(b["proposal_states"][ci, si], b["proposal_momenta"][ci, si]) - h0
            rmse.append(np.sqrt(np.mean(dh ** 2)))
        rmse = np.array(rmse)
        slope = np.polyfit(np.log(lad), np.log(rmse), 1)[0]
        rev = (np.linalg.norm(b["reverse_states"][ci, base] - probe_q, axis=1)
               + np.linalg.norm(b["reverse_momenta"][ci, base] + probe_p, axis=1))
        vin, vout = b["volume_input"], b["volume_output"][ci]
        X = np.c_[vin, np.ones(len(vin))]
        coef = np.linalg.lstsq(X, vout, rcond=None)[0]
        _, logdet = np.linalg.slogdet(coef[:-1].T)
        pv = pn["panel_centered_samples"][ci][..., 0]
        acc = float(pn["panel_accepted"][ci].mean())
        row = dict(candidate_id=cid, energy_rmse=float(rmse[base]), energy_slope=float(slope),
                   reverse_p95=float(np.percentile(rev, 95)), volume_logdet_abs=float(abs(logdet)),
                   acceptance_rate=acc, panel_mean_v=float(pv.mean()), panel_var_v=float(pv.var(ddof=1)),
                   panel_ess_v=ess(pv), panel_rhat_v=split_rhat(pv))
        row["validity_score"] = (
            0.24 * linear(row["energy_rmse"], 0.01, 0.18)
            + 0.24 * linear(row["reverse_p95"], 1e-8, 5e-3)
            + 0.20 * linear(row["volume_logdet_abs"], 1e-5, 0.08)
            + 0.16 * linear(abs(row["panel_var_v"] - SV ** 2) / SV ** 2, 0.08, 0.55)
            + 0.16 * linear(abs(0.82 - acc), 0.25, 0.80))
        row["_rmse_ladder"] = rmse.tolist()
        rows.append(row)
    return b, pn, rows, lad


def classify(rows):
    """Failure-mode labels from the audit evidence (thresholds follow the scoring ladder)."""
    out = {}
    for r in rows:
        energy_bad = r["energy_rmse"] > 0.18
        rev_bad = r["reverse_p95"] > 5e-3
        vol_bad = r["volume_logdet_abs"] > 0.08
        if vol_bad and energy_bad:
            # volume change; sign of the log-det separates contraction from energy-gaining drift
            out[r["candidate_id"]] = "__vol"
        elif vol_bad:
            out[r["candidate_id"]] = "volume_loss"
        elif energy_bad and not rev_bad:
            out[r["candidate_id"]] = "coordinate_mismatch"
        elif rev_bad:
            out[r["candidate_id"]] = "__rev"
        elif energy_bad:
            out[r["candidate_id"]] = "energy_drift"
        else:
            out[r["candidate_id"]] = "valid_transition"
    return out


def infer_transition(b, sel_idx, lad):
    """Pick (scheme, n_steps) that best reproduces the selected candidate's proposals (median error)."""
    best = None
    for scheme in ("dkd", "kdk"):
        for n in range(1, 41):
            err = 0.0
            for si in range(len(lad)):
                q, p = integrate(b["probe_states"], b["probe_momenta"], lad[si], n, scheme)
                dq = np.linalg.norm(q - b["proposal_states"][sel_idx, si], axis=1)
                dp = np.linalg.norm(p - b["proposal_momenta"][sel_idx, si], axis=1)
                err += np.nanmedian(np.where(np.isfinite(dq + dp), dq + dp, 1e9))
            if best is None or err < best[0]:
                best = (err, scheme, n)
    return best


def lagged_gradient_error(b, ci, lad):
    """Evidence for delayed response: replay with a one-step-stale kick gradient."""
    q, p = b["probe_states"], b["probe_momenta"]
    eps = lad[0]
    prev = q.copy()
    for _ in range(18):
        q = q + 0.5 * eps * (p @ GINV)
        g = grad_potential(prev)
        prev = q.copy()
        p = p - eps * g
        q = q + 0.5 * eps * (p @ GINV)
    return float(np.median(np.linalg.norm(q - b["proposal_states"][ci, 0], axis=1)))


def terminal_drift_coef(b, ci, lad, scheme, n):
    """Regression coefficient of the proposal's position residual on eps*G*p_final (terminal imbalance)."""
    eps = lad[0]
    q, p = integrate(b["probe_states"], b["probe_momenta"], eps, n, scheme)
    rq = b["proposal_states"][ci, 0] - q
    pg = eps * (p @ GINV)
    return float((rq * pg).sum() / (pg * pg).sum())


# ----------------------------------------------------------- replay
def replay(q0, momenta, uniforms, eps, n_steps, scheme, audit_n):
    nch, nt, _ = momenta.shape
    states = np.zeros((nch, nt, D))
    prop = np.zeros((nch, nt, D))
    dh = np.zeros((nch, nt))
    ap = np.zeros((nch, nt))
    acc = np.zeros((nch, nt), dtype=bool)
    q = q0.copy()
    for t in range(nt):
        p = momenta[:, t]
        qn, pn_ = integrate(q, p, eps, n_steps, scheme)
        d = hamiltonian(qn, pn_) - hamiltonian(q, p)
        d = np.where(np.isfinite(d), d, np.inf)
        a = np.minimum(1.0, np.exp(-np.minimum(d, 700.0)))
        ok = uniforms[:, t] < a
        q = np.where(ok[:, None], qn, q)
        states[:, t], prop[:, t], dh[:, t], ap[:, t], acc[:, t] = q, qn, d, a, ok
    return dict(states=states, proposal=prop, delta_h=dh, accept_prob=ap, accepted=acc,
                audit=dict(accepted_latent=states[:, :audit_n], proposal_latent=prop[:, :audit_n],
                           delta_h=dh[:, :audit_n], accept_prob=ap[:, :audit_n],
                           accepted=acc[:, :audit_n]))


def main():
    b, pn, rows, lad = candidate_audit()
    ids = [r["candidate_id"] for r in rows]

    cols = M["audit_columns"]
    with open(os.path.join(OUT, "kernel_audit.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] if c == "candidate_id" else repr(float(r[c])) for c in cols])

    sel_idx = int(np.argmax([r["validity_score"] for r in rows]))
    sel = ids[sel_idx]

    # ---- failure modes
    prelim = classify(rows)
    modes = {}
    evidence = {}
    for i, r in enumerate(rows):
        lab = prelim[r["candidate_id"]]
        if lab == "__vol":
            # positive log-det (expansion) with gaining energy -> energy drift;
            # contraction -> volume loss. Sign comes from the affine-map fit.
            X = np.c_[b["volume_input"], np.ones(len(b["volume_input"]))]
            A = np.linalg.lstsq(X, b["volume_output"][i], rcond=None)[0][:-1].T
            sign_logdet = np.linalg.slogdet(A)[1]
            lab = "volume_loss" if sign_logdet < 0 else "energy_drift"
            evidence[r["candidate_id"]] = dict(signed_logdet=float(sign_logdet))
        elif lab == "__rev":
            # reversibility defect: stale-gradient replay vs terminal drift imbalance
            lag_err = lagged_gradient_error(b, i, lad)
            coef = terminal_drift_coef(b, i, lad, "dkd", 18)
            # terminal imbalance = position residual is almost entirely a multiple of eps*G*p_final
            q, p = integrate(b["probe_states"], b["probe_momenta"], lad[0], 18, "dkd")
            rq = b["proposal_states"][i, 0] - q
            pg = lad[0] * (p @ GINV)
            r2 = 1 - ((rq - coef * pg) ** 2).sum() / (rq ** 2).sum()
            lab = "terminal_imbalance" if r2 > 0.9 else "delayed_response"
            evidence[r["candidate_id"]] = dict(lagged_gradient_replay_err=lag_err,
                                               terminal_drift_coef=coef, terminal_drift_R2=float(r2))
        modes[r["candidate_id"]] = lab
    # the selected valid candidate must carry the valid label
    assert modes[sel] == "valid_transition", modes
    assert set(modes.values()) <= set(LABELS)
    json.dump({k: modes[k] for k in ids}, open(os.path.join(OUT, "failure_modes.json"), "w"), indent=2)

    # ---- infer the replay map from the selected candidate
    err, scheme, n_steps_inf = infer_transition(b, sel_idx, lad)
    assert n_steps_inf == S["integration_steps"], (n_steps_inf, S["integration_steps"])
    sel_row = rows[sel_idx]
    json.dump(dict(
        selected_candidate=sel, candidate_id=sel, label=modes[sel],
        validity_score=sel_row["validity_score"],
        inferred_scheme=("position-Verlet / drift-kick-drift leapfrog (half drift, full kick, half drift)"
                         if scheme == "dkd" else "velocity-Verlet leapfrog"),
        scheme_code=scheme, kinetic_metric="velocity = inverse_mass_matrix @ p",
        integration_steps=int(n_steps_inf), inferred_integration_steps=int(n_steps_inf),
        step_size=S["step_size"], holdout_step_size=S["holdout_step_size"],
        holdout_integration_steps=S["holdout_integration_steps"],
        inference_median_position_plus_momentum_error_summed_over_ladder=err,
        all_validity_scores={r["candidate_id"]: r["validity_score"] for r in rows},
        failure_mode_evidence=evidence), open(os.path.join(OUT, "selected_kernel.json"), "w"), indent=2)

    # ---- production replay
    q0 = np.load(os.path.join(DATA, "initial_latent_states.npy"))
    mom = np.load(os.path.join(DATA, "transition_momenta.npy"))
    uni = np.load(os.path.join(DATA, "transition_uniforms.npy"))
    nch, nt = uni.shape
    assert nt == S["total_transitions"] and nch == S["n_chains"]
    prod = replay(q0, mom, uni, S["step_size"], n_steps_inf, scheme, S["audit_transitions"])
    wu = S["warmup_transitions"]
    np.savez(os.path.join(OUT, "transition_audit.npz"), **prod["audit"])
    latent = prod["states"][:, wu:]
    cent = to_centered(latent)
    np.save(os.path.join(OUT, "latent_samples.npy"), latent)
    np.save(os.path.join(OUT, "samples.npy"), cent)

    # ---- held-out replay
    hq0 = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
    hmom = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
    huni = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
    hold = replay(hq0, hmom, huni, S["holdout_step_size"], S["holdout_integration_steps"], scheme,
                  S["holdout_audit_transitions"])
    np.savez(os.path.join(OUT, "holdout_transition_audit.npz"), **hold["audit"])
    np.save(os.path.join(OUT, "holdout_terminal_states.npy"), hold["states"][:, -1])

    # ---- energy diagnostics (kept transitions)
    kdh = np.abs(prod["delta_h"][:, wu:])
    kacc = prod["accepted"][:, wu:]
    with open(os.path.join(OUT, "energy_diagnostics.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["chain_id", "acceptance_rate", "mean_abs_delta_h", "p95_abs_delta_h", "max_abs_delta_h"])
        for c in range(nch):
            w.writerow([c, kacc[c].mean(), kdh[c].mean(), np.percentile(kdh[c], 95), kdh[c].max()])

    # ---- funnel profile
    bins = list(csv.DictReader(open(os.path.join(DATA, "profile_bins.csv"))))
    v = cent[..., 0]
    r2 = (cent[..., 1:] ** 2).sum(-1)
    vf, rf = v.ravel(), r2.ravel()
    with open(os.path.join(OUT, "funnel_profile.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bin_id", "v_left", "v_right", "count", "fraction", "mean_v", "mean_radius2",
                    "expected_radius2"])
        for k, bn in enumerate(bins):
            lo, hi = float(bn["v_left"]), float(bn["v_right"])
            m = (vf >= lo) & ((vf < hi) | ((k == len(bins) - 1) & (vf <= hi)))
            cnt = int(m.sum())
            if cnt:
                w.writerow([int(bn["bin_id"]), lo, hi, cnt, cnt / vf.size, vf[m].mean(), rf[m].mean(),
                            (D - 1) * np.exp(vf[m]).mean()])
            else:
                w.writerow([int(bn["bin_id"]), lo, hi, 0, 0.0, "", "", ""])

    # ---- diagnostics
    z = latent_z(cent).reshape(-1, D)
    diag = dict(
        mean_v=float(vf.mean()), var_v=float(vf.var(ddof=1)), mean_radius2=float(rf.mean()),
        split_rhat_v=split_rhat(v), ess_v=ess(v), split_rhat_radius2=split_rhat(r2), ess_radius2=ess(r2),
        overall_acceptance_rate=float(kacc.mean()),
        chain_acceptance_rates=[float(x) for x in kacc.mean(1)],
        mean_abs_delta_h=float(kdh.mean()), p95_abs_delta_h=float(np.percentile(kdh, 95)),
        max_abs_delta_h=float(kdh.max()),
        latent_mean_abs_max=float(np.abs(z.mean(0)).max()), latent_var_abs_max=float(np.abs(z.var(0, ddof=1)).max()),
        left_tail_prob_v_lt_minus5=float((vf < -5).mean()), right_tail_prob_v_gt_5=float((vf > 5).mean()))
    json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=2)

    # ---- figure
    fig, ax = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    for c in range(nch):
        ax[0, 0].plot(v[c], lw=0.6, label=f"chain {c}")
    ax[0, 0].set(title="Production trace of v (kept)", xlabel="transition", ylabel="v")
    ax[0, 0].legend(fontsize=7)
    ax[0, 1].scatter(vf, np.log(rf + 1e-12), s=2, alpha=0.3)
    vg = np.linspace(vf.min(), vf.max(), 100)
    ax[0, 1].plot(vg, np.log((D - 1) * np.exp(vg)), "r--", lw=1, label="log E[r²|v]")
    ax[0, 1].set(title="Funnel: v vs log radius²", xlabel="v", ylabel="log r²")
    ax[0, 1].legend(fontsize=7)
    sc = [r["validity_score"] for r in rows]
    colors = ["tab:green" if i == sel_idx else "tab:gray" for i in range(len(ids))]
    ax[1, 0].bar(range(len(ids)), sc, color=colors)
    ax[1, 0].set_xticks(range(len(ids)))
    ax[1, 0].set_xticklabels([f"{i[-2:]}\n{modes[i].replace('_', ' ')}" for i in ids], fontsize=7)
    ax[1, 0].set(title="Candidate validity score (green = selected)", ylim=(0, 1))
    ax[1, 1].hist(np.clip(prod["delta_h"][:, wu:].ravel(), -2, 2), bins=60)
    ax[1, 1].set(title="Production ΔH (kept, clipped ±2)", xlabel="ΔH")
    fig.savefig(os.path.join(OUT, "overview.png"), dpi=130)
    plt.close(fig)

    print("selected", sel, scheme, n_steps_inf)
    print(json.dumps(modes))
    print(json.dumps(diag, indent=1))


if __name__ == "__main__":
    main()
