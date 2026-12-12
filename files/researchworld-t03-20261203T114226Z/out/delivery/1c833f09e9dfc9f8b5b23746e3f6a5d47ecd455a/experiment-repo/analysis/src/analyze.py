"""From raw run files (npz) to the delivered result tables (results/*.csv). Usage:
    python3 analyze.py <runs_dir> <refs_dir|-> <out_dir>
Every number in the paper comes from a row of these files; the functions used are in metrics.py / explain.py.

Cell key = (dataset, model, explainer, m, space). Instance set 'random' = instances with index < N (first N of the fixed random
permutation of the test set); 'stratified' sets come from `strat.py` (own index range, own rows).
"""
import os, sys, json, glob, pickle, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import metrics as M, explain as E, data as D, plan as PL

EPS0, THR0, LOW0 = M.EPS0, M.THR0, M.LOW0
BB = ("mlp", "svm")
R_HEAD = 10


class Store:
    """Index of npz files by cell. get(cell, kmax, ilo, ihi) -> (inst indices, phi (n, R, d), fx) for instances that have
    runs 0..kmax-1 (chunks along instances and runs are stitched)."""
    def __init__(self, runs_dir):
        self.files = {}
        for f in sorted(glob.glob(f"{runs_dir}/*.npz")):
            b = os.path.basename(f)[:-4]; ds, model, expl, m, space, ir, kr = b.split("__")
            key = (ds, model, expl, int(m[1:]), space)
            i0, i1 = map(int, ir[1:].split("-")); k0, k1 = map(int, kr[1:].split("-"))
            self.files.setdefault(key, []).append((i0, i1, k0, k1, f))
        self.cache = {}

    def cells(self): return sorted(self.files)

    def _load(self, key):
        if key in self.cache: return self.cache[key]
        P = {}; FX = {}
        for i0, i1, k0, k1, f in self.files[key]:
            z = np.load(f); phi, fx, inst, runs = z["phi"], z["fx"], z["inst"], z["runs"]   # load each array once
            for a, i in enumerate(inst):
                FX[int(i)] = float(fx[a])
                for b, k in enumerate(runs): P[(int(i), int(k))] = phi[a, b].copy()
        self.cache[key] = (P, FX); return P, FX

    def get(self, key, kmax, ilo=0, ihi=10 ** 9, kmin=0):
        if key not in self.files: return None
        P, FX = self._load(key)
        insts = sorted({i for (i, k) in P if ilo <= i < ihi})
        ok = [i for i in insts if all((i, k) in P for k in range(kmin, kmax))]
        if not ok: return None
        phi = np.stack([np.stack([P[(i, k)] for k in range(kmin, kmax)]) for i in ok])
        return np.array(ok), phi, np.array([FX[i] for i in ok])


def regime_info(expl, d, m):
    expl = expl[:-3] if expl.endswith("_rb") else expl      # redrawn-background rows: same budget accounting
    """(regime, n_enumerated, n_random_evals, m_eff). m_eff = coalition evaluations actually used."""
    if expl == "perm":
        npm = max(1, m // (2 * d + 1)); return "random", 0, npm * (2 * d + 1), npm * (2 * d + 1)   # random at every budget
    n, enum, rnd, nfull, ns = E.kernel_split(d, m)
    return E.regime(d, m), enum, rnd, n


def dflt(expl, d): return PL.default_m(expl, d)


def instance_table(phi, eps_list=M.EPS_GRID, ref=None):
    """Per-instance primary scores, chance levels, secondary metrics for phi (n, R, d)."""
    rows = []
    for a in range(len(phi)):
        p, sec = M.instance_pair_agreement(phi[a], eps_list); uni, prm = M.instance_chance(phi[a], eps_list)
        r = dict(); 
        for e in eps_list: r[f"p_{e}"] = p[e]; r[f"l2_{e}"] = sec[e]; r[f"chu_{e}"] = uni[e]; r[f"chp_{e}"] = prm[e]
        r.update(M.instance_secondary(phi[a]))
        if ref is not None and ref[a] is not None:
            pr = M.instance_vs_ref(phi[a], ref[a], eps_list)
            for e in eps_list: r[f"pref_{e}"] = pr[e]
        mean = phi[a].mean(0)
        r["margin_mean"] = M.margin_rel(mean)                                     # margin from the many-run mean (plug-in)
        r["margin_single"] = float(np.mean([M.margin_rel(v) for v in phi[a]]))    # run's own margin, averaged over runs
        r["norm_mean"] = float(np.linalg.norm(mean))
        r["var_runs"] = M.run_variance(phi[a]) if phi.shape[1] > 1 else np.nan
        half = phi.shape[1] // 2
        r["margin_half1"] = M.margin_rel(phi[a, :half].mean(0)); r["margin_half2"] = M.margin_rel(phi[a, half:2 * half].mean(0))
        rows.append(r)
    return pd.DataFrame(rows)


def load_refs(refs_dir, ds, model, inst, space="prob"):
    """Reference phi* (n, d) or None entries, from refs/{ds}__{model}.npz (arrays: inst, phi, kind);
    the log-odds closed form of the LR is refs/{ds}__lr_logit.npz."""
    if refs_dir in (None, "-"): return None, None
    f = f"{refs_dir}/{ds}__{model}{'_logit' if space == 'logit' else ''}.npz"
    if not os.path.exists(f): return None, None
    z = np.load(f, allow_pickle=True); idx = {int(i): a for a, i in enumerate(z["inst"])}
    return [z["phi"][idx[i]] if i in idx else None for i in inst], str(z["kind"])


def cell_row(ds, model, expl, m, space, inst, phi, ref, refkind, iset, stage_N, thr_lo=LOW0):
    d = phi.shape[2]; N, R = phi.shape[:2]
    reg, enum, rnd, meff = regime_info(expl, d, m)
    it = instance_table(phi, ref=ref)
    row = dict(dataset=ds, model=model, model_class="blackbox" if model in BB else "calibration", explainer=expl, m=m, m_eff=meff,
               is_default=int(m == dflt(expl, d)), instance_set=iset, background="fixed", d=d, B=PL.B, output_space=space,
               regime=reg, n_enumerated=enum, frac_random_budget=rnd / meff, N=N, R=R)
    p = it[f"p_{EPS0}"].values; lo, hi = M.boot_ci(p)
    row.update(p_agree=float(p.mean()), ci_lo=lo, ci_hi=hi, chance_uniform=float(it[f"chu_{EPS0}"].mean()),
               chance_perm=float(it[f"chp_{EPS0}"].mean()), p_agree_l2=float(it[f"l2_{EPS0}"].mean()),
               wilson_lo=M.wilson(float(p.mean()), len(p))[0], wilson_hi=M.wilson(float(p.mean()), len(p))[1],
               verdict_wilson=M.verdict(*M.wilson(float(p.mean()), len(p))),
               verdict=M.verdict(lo, hi), n_to_decide=(M.n_to_decide(p.mean()) if M.verdict(lo, hi) == "undecided" else np.nan))
    for c in ("top1", "topk_jaccard", "sign_all", "cosine", "rel_l2"): row[c] = float(it[c].mean())
    row["flip_rate_plain"] = 1 - row["top1"]
    if f"pref_{EPS0}" in it:
        pr_all = it[f"pref_{EPS0}"].values; ok = ~np.isnan(pr_all)       # instances that have a reference (first 10/40 of the sample for exact ones)
        pr = pr_all[ok]; rlo, rhi = M.boot_ci(pr)
        row.update(p_vs_ref=float(pr.mean()), p_vs_ref_lo=rlo, p_vs_ref_hi=rhi, ref_kind=refkind, n_ref=int(ok.sum()),
                   p_agree_refsub=float(p[ok].mean()))                    # run-vs-run agreement on the same instances, for comparison
    row["margin_half_corr"] = float(np.corrcoef(it.margin_half1, it.margin_half2)[0, 1]) if N > 3 and R >= 4 else np.nan
    # tolerance-aware wrapper: ordering of regret-based vs plain flip
    return row, it


def sweep_rows(base, it):
    out = []
    for e in M.EPS_GRID:
        p = it[f"p_{e}"].values; lo, hi = M.boot_ci(p)
        for thr in M.THRESH_GRID:
            out.append(dict(base, eps=e, threshold=thr, p_agree=float(p.mean()), ci_lo=lo, ci_hi=hi,
                            chance_uniform=float(it[f"chu_{e}"].mean()), chance_perm=float(it[f"chp_{e}"].mean()),
                            verdict=M.verdict(lo, hi, thr=thr, low=LOW0)))
    return out


def main(runs_dir, refs_dir, out):
    os.makedirs(out, exist_ok=True)
    S = Store(runs_dir); cells, sweep, inst_rows = [], [], []
    base_keys = ("dataset", "model", "explainer", "m", "is_default", "instance_set")
    # ---- headline / calibration / grid cells: first R_HEAD runs at default, all available (<=20) elsewhere on first 40 instances
    for key in S.cells():
        ds, model, expl, m, space = key
        d = PL.DIM[ds]; isdef = (m == dflt(expl, d))
        if expl.endswith("_rb"):          # redrawn-background rows: first 50 random-sample instances, own table, never pooled
            g = S.get(key, R_HEAD, 0, PL.N_REDRAW)
            if g is not None:
                inst, phi, fx = g; row, it = cell_row(ds, model, expl, m, space, inst, phi, None, None, "random_first50", len(inst))
                row["table"] = "redrawn"; row["background"] = "redrawn"; cells.append(row)
                it.insert(0, "instance", inst); it.insert(0, "table", "redrawn")
                for k in ("dataset", "model", "explainer", "m", "instance_set"): it.insert(0, k, row[k])
                it["pred_prob"] = fx; inst_rows.append(it)
            continue
        if space == "logit":      # LR log-odds sanity cells (calibration): own table, never pooled with probability-space cells
            g = S.get(key, R_HEAD, 0, PL.strat_from(ds))
            if g is not None:
                inst, phi, fx = g; ref, rk = load_refs(refs_dir, ds, model, inst, space)
                row, it = cell_row(ds, model, expl, m, space, inst, phi, ref, rk, "random", len(inst))
                row["table"] = "logit_calibration"; cells.append(row)
                it.insert(0, "instance", inst); it.insert(0, "table", "logit_calibration")
                for k in ("dataset", "model", "explainer", "m", "instance_set"): it.insert(0, k, row[k])
                it["pred_prob"] = fx; inst_rows.append(it)
            continue
        for iset, (ilo, ihi) in dict(random=(0, PL.strat_from(ds))).items():
            if isdef:
                g = S.get(key, R_HEAD, ilo, ihi)             # headline: all random-sample instances with >= 10 runs
            else:
                g = None
            if g is not None:
                inst, phi, fx = g
                ref, rk = load_refs(refs_dir, ds, model, inst)
                row, it = cell_row(ds, model, expl, m, space, inst, phi, ref, rk, iset, len(inst))
                row["table"] = "headline"; cells.append(row); sweep += sweep_rows({k: row[k] for k in base_keys + ("table", "model_class", "regime", "d", "output_space")}, it)
                it.insert(0, "instance", inst); it.insert(0, "table", "headline")
                for k in ("dataset", "model", "explainer", "m", "instance_set"): it.insert(0, k, row[k])
                it["pred_prob"] = fx; inst_rows.append(it)
            # grid points: first 40 instances, all runs up to 20 available (R given by availability)
            if (ds in PL.GRID_DS) and ds and model in BB and expl in ("kernel", "perm"):
                kmax = 20 if (m != max(PL.grid_points(ds)[expl]) or ds in ("pima", "acs_income")) else 10
                g = S.get(key, kmax, 0, PL.N_GRID)
                if g is not None:
                    inst, phi, fx = g
                    ref, rk = load_refs(refs_dir, ds, model, inst)
                    row, it = cell_row(ds, model, expl, m, space, inst, phi, ref, rk, "random_first40", len(inst))
                    row["table"] = "grid"; cells.append(row)
                    it.insert(0, "instance", inst); it.insert(0, "table", "grid")
                    for k in ("dataset", "model", "explainer", "m", "instance_set"): it.insert(0, k, row[k])
                    it["pred_prob"] = fx; inst_rows.append(it)
    # ---- stratified set (margin strata chosen from independent screening runs; strat.py), black-box cells at default budget
    selp = f"{out}/strat_selection.csv"
    if os.path.exists(selp):
        sel = pd.read_csv(selp)
        for key in S.cells():
            ds, model, expl, m, space = key
            if ds not in PL.STRAT_DS or model not in BB or space != "prob" or m != dflt(expl, PL.DIM[ds]): continue
            s_ = sel[(sel.dataset == ds) & (sel.model == model)]
            g = S.get(key, R_HEAD, PL.strat_from(ds), 10 ** 9)
            if g is None or s_.empty: continue
            inst, phi, fx = g; keep = [a for a, i in enumerate(inst) if i in set(s_.instance)]
            if not keep: continue
            inst, phi, fx = inst[keep], phi[keep], fx[keep]
            row, it = cell_row(ds, model, expl, m, space, inst, phi, None, None, "stratified", len(inst))
            row["table"] = "stratified"; cells.append(row)
            it.insert(0, "instance", inst); it.insert(0, "table", "stratified")
            for k in ("dataset", "model", "explainer", "m", "instance_set"): it.insert(0, k, row[k])
            it["pred_prob"] = fx
            sm = s_.set_index("instance"); it["margin_screen"] = [float(sm.screen_margin[i]) for i in inst]; it["stratum_lo"] = [float(sm.stratum_lo[i]) for i in inst]
            inst_rows.append(it)
    pd.DataFrame(cells).to_csv(f"{out}/cells.csv", index=False)
    pd.DataFrame(sweep).to_csv(f"{out}/sweep.csv", index=False)
    if inst_rows: pd.concat(inst_rows).to_csv(f"{out}/instances.csv", index=False)
    print("cells", len(cells), "sweep", len(sweep))


if __name__ == "__main__":
    main(*sys.argv[1:4])
