"""results/tidy/checks.csv (pass/fail of the numeric checks P1-P6) and results/tidy/compute.csv (CPU time used).
  python code/scripts/checks.py   [runs the unit tests with pytest, then reads the tidy tables]"""
import glob, os, subprocess, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..", "..", "results")
OUT = os.path.join(R, "tidy")
CODE = os.path.join(HERE, "..")


def pytest(test):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", f"tests/{test}"], cwd=CODE, capture_output=True, text=True)
    return "pass" if r.returncode == 0 else "FAIL", r.stdout.strip().splitlines()[-1]


rows = []
for chk, desc, test in [
    ("P1", "logistic-normal oracle ILR-ball volume = closed form; Dirichlet a->a+1 shift under the Aitchison measure (D=3 grid)", "test_oracle.py"),
    ("P3", "radial/MIS volume estimators vs grid and closed forms (ILR ball sqrt(D) V r^{D-1} prod c_i; L1 corner (r/2)^{D-1}/(D-1)!)", "test_volumes.py"),
    ("P5", "one-hot targets: L1/TV, Hellinger, KL, Linf give exactly the LAC sets; L2 is the x-adaptive rule", "test_trackc.py")]:
    s, line = pytest(test)
    rows.append(dict(check=chk, what=desc, status=s, evidence=f"pytest tests/{test}: {line}"))
cb = pd.read_csv(f"{OUT}/coverage_band.csv")
n_all, ks_all = len(cb), int((cb.ks_p < 0.01).sum())
cb = cb[cb.theory_sd.notna()] if "theory_sd" in cb else cb
ok = cb.frac_outside99 <= 0.02 + 3 * np.sqrt(0.01 * 0.99 / cb.K.iloc[0])
rows.append(dict(check="P4", what="coverage given the calibration set follows Beta(n+1-l,l): KS p-value of K calibration redraws vs the exact law, and fraction outside the 99% band",
                 status="pass" if (cb.ks_p < 0.001).mean() < 0.02 and ok.mean() > 0.95 else "FAIL",
                 evidence=f"coverage_band.csv: {len(cb)} (cell x method) rows with a Beta band ({n_all} with the Mondrian rows: {ks_all} with KS p<0.01, {ks_all / n_all:.3f}), K={int(cb.K.iloc[0])} redraws; share with KS p<0.01: {(cb.ks_p<0.01).mean():.3f} (expected 0.01), mean fraction outside 99% band {cb.frac_outside99.mean():.4f} (expected 0.01); methods with deviations: "
                          + ",".join(sorted(set(cb[cb.ks_p < 0.001].method)))))
cs = pd.read_csv(f"{OUT}/coverage_synth.csv", usecols=["family", "method", "band_applies", "in_band99", "in_band95"])
cs = cs[cs.band_applies == True]
rows.append(dict(check="P4/H1", what="share of (cell x method x redraw) pooled test coverages inside the Beta-binomial band (n_test=20000)", status="pass" if cs.in_band99.mean() > 0.97 else "FAIL",
                 evidence=f"synthetic: {len(cs)} runs, inside 99% band {cs.in_band99.mean():.4f} (expected 0.99), inside 95% band {cs.in_band95.mean():.4f} (expected 0.95)"))
rs = pd.read_csv(f"{OUT}/real_coverage.csv")
rs = rs[rs.band_applies == True]
rows.append(dict(check="P4/H1 (real)", what="same on CIFAR-10H and topics, discrete scores (ties) may over-cover", status="info",
                 evidence=f"{len(rs)} runs, inside 99% band {rs.in_band99.mean():.4f}; mean coverage - 0.9 = {(rs.coverage-0.9).mean():+.4f}; mean frac of tied calibration scores {rs.frac_ties_cal.mean():.4f}"))
# P6 closed form: Aitchison distance from an interior yhat to a target with k zeros replaced by eps grows like sqrt(k(D-k)/D) log(1/eps)
sys.path.insert(0, os.path.join(CODE, "src"))
from comp import geometry as G
rg = np.random.default_rng(0)
res = []
for D in (3, 5, 10):
    for k in range(1, D):
        yh = rg.dirichlet(np.ones(D) * 3)
        ys = np.r_[np.zeros(k), rg.dirichlet(np.ones(D - k))][None]
        ee = 10.0 ** -np.arange(50.0, 300.0, 50.0)  # asymptotic regime (distance = sqrt((aL+c)^2+d^2), L = log 1/eps)
        dist = np.array([np.linalg.norm(G.ilr(G.replace_zeros(ys, e)) - G.ilr(yh[None])) for e in ee])
        slope = np.polyfit(np.log(1 / ee), dist, 1)[0]
        res.append((D, k, slope, np.sqrt(k * (D - k) / D)))
res = np.array(res)
rows.append(dict(check="P6 (closed form)", what="slope of Aitchison distance to a target with k replaced zeros against log(1/eps) equals sqrt(k(D-k)/D)",
                 status="pass" if np.abs(res[:, 2] / res[:, 3] - 1).max() < 0.01 else "FAIL",
                 evidence=f"D in {{3,5,10}}, k=1..D-1: max relative error {np.abs(res[:,2]/res[:,3]-1).max():.2e}"))
es = pd.read_csv(f"{OUT}/eps_sweep.csv")
g = es.groupby("eps")[["worst_gap_mean", "coverage_mean"]].mean()
rows.append(dict(check="P6", what="zero-replacement eps: validity unaffected, efficiency and conditional coverage change (CIFAR-10H, ResNet-20, mean over methods)", status="info",
                 evidence="; ".join(f"eps={e:g}: cov {r.coverage_mean:.3f}, worst gap {r.worst_gap_mean:.3f}" for e, r in g.iterrows())))
pd.DataFrame(rows).to_csv(f"{OUT}/checks.csv", index=False)
print(pd.DataFrame(rows)[["check", "status"]])
# compute accounting: per-unit wall seconds recorded by the runners (one process per unit); jobs ran concurrently on a loaded host
comp = []
for kind, pat in [("synthetic replicates", "synth/*.csv"), ("synthetic K-redraw band runs", "band/*.csv"), ("CIFAR-10H / topics runs", "real/*.csv"),
                  ("n and zero-replacement sweeps (synthetic)", "[ne][sp]*sweep/*.csv"), ("reruns after the volume fix (dirL, dirL_h)", "*_fix/*.csv"),
                  ("Javanmardi et al. scores (paired runs)", "jav/*.csv")]:
    tot, n = 0.0, 0
    for f in glob.glob(f"{R}/{pat}"):
        d = pd.read_csv(f)
        if "secs" in d:
            u = d.drop_duplicates(subset=[c for c in ("family_noise", "D", "regime", "het", "seed", "model", "n_cal", "eps", "K") if c in d])
            tot += u.secs.sum(); n += len(u)
    comp.append(dict(part=kind, units=n, process_seconds=tot, cpu_hours_upper_bound=tot / 3600))
comp.append(dict(part="Track C (CIFAR-10 softmax, 4 ResNets x 3 n_cal x 2 alpha x 100 splits)", units=2400, process_seconds=np.nan, cpu_hours_upper_bound=np.nan))
pd.DataFrame(comp).to_csv(f"{OUT}/compute.csv", index=False)
print(pd.DataFrame(comp))
