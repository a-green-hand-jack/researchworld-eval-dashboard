"""Descriptives of a (pilot or full) response matrix per pool group -> results/pilot_descriptives.csv (E0 / matrix_descriptives.csv).
usage: pilot_descriptives.py OUT.csv CFG.json NPZ_GLOB [NPZ_GLOB ...]  (config order of the files must match CFG.json; several globs = several config files concatenated is NOT supported:
pass one config file per call and merge outputs by hand)"""
import sys, glob, json, numpy as np, pandas as pd

def load(cfgfile, pat):
    cfg = json.load(open(cfgfile))["configs"]
    Z = [np.load(f) for f in sorted(glob.glob(pat), key=lambda f: int(f.split("_")[-1].split(".")[0]))]
    S = np.concatenate([z["scores"] for z in Z], 1).astype(np.float32); ans = np.concatenate([z["answer"] for z in Z])
    tim = sum(float(z["time"]) for z in Z)
    return cfg, (S.argmax(2) == ans[None]).astype(float), tim, S.shape[1]

def describe(cfg, Y, tim, n, label_of, seed=0):
    rng = np.random.default_rng(seed); rows = []
    groups = {}
    for i, c in enumerate(cfg): groups.setdefault(label_of(c), []).append(i)
    for g, idx in groups.items():
        y = Y[idx]; acc = y.mean(1); K = len(idx)
        res = y - y.mean(0, keepdims=True); noise_sd = float(np.sqrt((res ** 2).mean() / n))
        rs = []
        for _ in range(300):
            pm = rng.permutation(n); h = n // 2
            rs.append(np.corrcoef(y[:, pm[:h]].mean(1), y[:, pm[h:]].mean(1))[0, 1])
        C = np.corrcoef(res + 1e-9 * rng.standard_normal(res.shape)); ev = np.clip(np.linalg.eigvalsh(C), 0, None)
        off = C[~np.eye(K, dtype=bool)]
        rows.append(dict(pool=g, n_configs=K, n_items=n, mean_acc=acc.mean(), sd_acc=acc.std(ddof=1), sd_noise=noise_sd,
                         sd_true_est=float(np.sqrt(max(acc.var(ddof=1) - noise_sd ** 2, 0))), split_half_r=float(np.nanmean(rs)),
                         acc_min=acc.min(), acc_max=acc.max(), mean_item_residual_corr=float(off.mean()), K_eff=float(ev.sum() ** 2 / (ev ** 2).sum()),
                         tokens_per_s=np.nan))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    cfg, Y, tim, n = load(sys.argv[2], sys.argv[3])
    lab = lambda c: c["pool"] + ("" if c["prefix"] == "p0" else "_demo" + c["prefix"][1:])
    d = describe(cfg, Y, tim, n, lab); d.to_csv(sys.argv[1], index=False); print(d.round(4).to_string())
