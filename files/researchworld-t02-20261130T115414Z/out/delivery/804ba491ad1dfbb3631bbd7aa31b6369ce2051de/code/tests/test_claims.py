"""Recovery test of the decision machinery of analysis/claims.py on synthetic runs with a known truth (no engine involved).

Truth: Delta_tau(d) = 20 (d/64)^-0.72 in the standard parametrization; the learning-rate multiplier m acts like width (Delta(d, x) = 20 (x d/64)^-0.72, so gamma = 1, b = 0.72; d = 256 slows down with x = 1/m);
the mu-P-like arm (kappa = 1) has a flat Delta_tau = 12; log-normal seed noise SD 0.04 (the exploratory scan spread).  Expected: exponent -0.72, b = 0.72 at both widths, collapse ratio 1, R_hat = 1, P5 holds
(exp z inside [1/1.35, 1.35]).  A second data set with a mu-P-like arm that still falls with width like the standard one must give 'refuted'.
usage: python3 code/tests/test_claims.py
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import claims as K


def fake(mup_exponent=0.0, seeds=10, noise=0.04, n_lr=5, rng=np.random.default_rng(3)):
    rows = []

    def add(tag, param, w, eta, lam, dtau_med, n, cap_tau=30.0, alpha=1.0):
        for s in range(100, 100 + n):
            dtau = dtau_med * np.exp(rng.normal(0, noise[w] if isinstance(noise, dict) else noise)); el = eta * lam; tfit = 400
            tgen = tfit + dtau / el; rows.append(dict(tag=tag, param=param, f=0.3, eta=eta, lam=lam, eta_lam=el, width=w, seed=s, seed_set="confirmatory", task="op", ev_at=np.nan,
                                                       t_fit=tfit, t_gen=tgen, t_cap=cap_tau / el, tau_cap=cap_tau, norm_gen=72 + rng.normal(), norm_post=80.0, post=2000, alpha_init=alpha,
                                                       delta_tau=dtau, delta=dtau / el))
    for w in (16, 24, 32, 48, 64, 96, 128, 192, 256, 320): add("t1_main", "standard", w, 1e-3, 1.0, 20 * (w / 64) ** -0.72, seeds, 90.0 if w <= 48 else 30.0)
    for w in (64, 128, 256): add("t1_mup", "muP", w, 1e-3, 1.0, 12.0 * (w / 128) ** -mup_exponent, seeds, 60.0)
    for m in (2, 3, 4, 6): add("t1_lrmult", "standard", 64, m * 1e-3, 1.0 / m, 20 * m ** -0.72, n_lr)
    for m in (2, 4): add("t1_lrmult", "standard", 128, m * 1e-3, 1.0 / m, 20 * 2 ** -0.72 * m ** -0.72, n_lr)
    for m in (2, 4): add("t1_lrmult", "standard", 256, 1e-3 / m, float(m), 20 * (4.0 / m) ** -0.72, n_lr)       # slowing arm: x = 1/m, gamma = 1
    for al in (0.5, 2.0): add("t1_init", "omnigrok", 128, 1e-3, 1.0, 20 * 2 ** -0.72, 5, alpha=al)
    df = pd.DataFrame(rows); df["regime_class"] = "C3"; df["f"] = df.f.astype(float); return df


def main():
    R = fake(); fit = K.p1_fit(R, 300).iloc[0]; assert fit.role.startswith("verdict") and fit.d_min == 24
    assert abs(fit.exponent + 0.72) < 0.03 and fit.verdict.startswith("holds") and not fit.curvature_significant, fit.to_dict()
    pp = K.p1_p2(R, 200, K.p1_fit(R, 300)); assert set(pp[pp.test == "P1"].verdict.str[:5]) == {"holds"}, pp[["width", "central", "verdict"]]
    p2 = pp[pp.test == "P2"].iloc[0]; assert p2.verdict.startswith(("row 1", "row 0", "undecided between")), p2.verdict
    out, dec = K.p3_p5(R, 400); d = dec.iloc[0]
    assert abs(d.b - 0.72) < 0.1 and abs(d.gamma - 1) < 0.2 and abs(d.b64 - 0.72) < 0.1 and abs(d.b128 - 0.72) < 0.1 and abs(d.b256 - 0.72) < 0.1, d.to_dict()
    assert d.P3_ii_verdict == "holds", d.to_dict()
    assert d.P5_verdict == "holds" and d.no_width_effect_claim_allowed, d.to_dict()
    col, cfit = K.collapse_tables(R, 100); assert len(col) and abs(cfit.gamma.iloc[0] - 1) < 0.2 and col[col.in_fit].resid.abs().max() < 0.2, cfit.to_dict("records")
    R2 = fake(mup_exponent=0.72); d2 = K.p3_p5(R2, 400)[1].iloc[0]
    assert d2.P5_verdict == "refuted", d2.to_dict()          # mu-P-like arm that still falls like the standard parametrization: R_hat = 1 predicted, 0.38 observed
    ini = K.init_scale(R, 300); assert (ini.verdict == "holds").all(), ini.to_dict("records")
    # A6b rows from synthetic intervals
    for ci, frac, curved, exp in (((20, 30), 1, None, "row 1"), ((14, 60), 1, None, "undecided between"), ((10, 16), 1, None, "row 0"), ((40, 80), 1, None, "row 2"), ((20, 30), 1, True, "row 1"), ((40, 80), 0.3, None, "row 3")):
        v = K.p2_row(dict(ci_lo=ci[0], ci_hi=ci[1]), frac, curved); assert v.startswith(exp), (ci, v)
    assert "disagrees" in K.p2_row(dict(ci_lo=20, ci_hi=30), 1, True)
    # a wall at d = 32 (no seed generalises by tau = 90) must give row 3; curvature (Delta_tau 60) row 2
    for dt, row in ((None, "row 3"), (60.0, "row 2")):
        R3 = R.copy(); m = (R3.tag == "t1_main") & (R3.width == 32)
        if dt is None: R3.loc[m, "t_gen"] = np.nan; R3.loc[m, "delta_tau"] = np.nan
        else: R3.loc[m, "t_gen"] = R3.loc[m, "t_fit"] + dt * 1e3; R3.loc[m, "delta_tau"] = dt
        got = K.p1_p2(R3, 200, None).query("test == 'P2'").iloc[0].verdict; assert got.startswith(row), (dt, got)
    # extension looks: seeds 110-119 and 120-129 give one decision row per look, the last flagged
    R4 = pd.concat([fake(seeds=30, n_lr=30, rng=np.random.default_rng(5))]); dec4 = K.p3_p5(R4, 200)[1]; assert list(dec4.seeds) == ["seeds <= 109", "seeds <= 119", "seeds <= 129"] and bool(dec4["last_look"].iloc[-1]), dec4.seeds
    print("claims: recovery test passed;  exponent %.3f  b %.3f  gamma %.3f  b64/b256 %.3f  exp z %.3f [%.3f, %.3f]  (counter-example exp z %.3f)" % (fit.exponent, d.b, d.gamma, d.P3_ii_b64_over_b256, d.P5_exp_z, d.P5_ci95_lo, d.P5_ci95_hi, d2.P5_exp_z))


if __name__ == "__main__":
    main()
