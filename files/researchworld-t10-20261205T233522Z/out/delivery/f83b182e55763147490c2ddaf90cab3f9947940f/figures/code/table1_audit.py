"""Table 1 (C2a, C3): per dataset floor audit (asymptotic; no coverage claim). Reads experiment-repo's e2_audit.csv.
Writes tables/table1_audit.tex (main text: per dataset, the low-capacity learner with the largest V_r/sigma^2 point
estimate) and tables/table_a_e2_full.tex (appendix: every dataset x learner), booktabs fragments to \\input inside a
table environment. If the file also carries E4/E6 columns (`kind`, `vr_cv_labeled_mean`, `vr_cv_labeled_sd`,
`n_label_for_cv`) the CV estimate columns are added."""
import os
from common import *

TEX = {"_": r"\_", "%": r"\%", "&": r"\&"}
HIGH_CAP = {"hgb"}  # high-capacity check (DESIGN.md section 4): reported in the appendix, not used for the main row
C2A = 0.031         # Outline rev 4: V_r/sigma^2 <= 0.031 <=> R >= 0.985


def esc(s):
    return "".join(TEX.get(c, c) for c in str(s))


def num(x, p=4):
    t = f"{x:.{p}f}"
    return t.lstrip("-") if float(t) == 0 else t.replace("-", "$-$")


def binflag(r):
    """which of Y, f are binary (columns Y_binary, f_binary of e2_audit.csv)"""
    s = [n for n, v in (("Y", r.Y_binary), ("f", r.f_binary)) if v]
    return ",".join(s) if s else "none"


def nN(r):
    """headline (n, N) of e2_beta_clip.csv; the pools without a design (plankton, ballots) have none"""
    if pd.isna(r.n):
        return "--"
    k = lambda v: f"{int(v) // 1000}k" if int(v) % 1000 == 0 else str(int(v))
    return f"{k(r.n)}/{k(r.N)}"


def table(d, cv, compact):
    """compact (main text): dataset and learner in one column, binary Y/f in one column, R as a point value, the headline
    (n, N) and the two parts of the gap of shipped PPI++ over the efficient estimator (in sigma^2/n units) beside beta.
    full (appendix, every dataset x learner; n_pool and the binary flags are in Table 1): separate columns and the R interval."""
    if compact:
        cols = r"@{}l@{\hspace{4pt}}r@{\hspace{4pt}}c@{\hspace{4pt}}r@{\hspace{4pt}}r@{\hspace{4pt}}r@{\hspace{4pt}}r@{\hspace{4pt}}r@{\hspace{4pt}}r" + ("rr" if cv else "") + r"@{}"
        head = (r"Dataset (learner) & $n_{\mathrm{pool}}$ & bin. & $n/N$ & $V_r/\sigma^2$ [95\% CI] & $R$ & $\beta$ & "
                r"miscal. & clip")
    else:
        cols, head = r"@{}llrrc" + ("rr" if cv else "") + r"@{}", (r"Dataset & Learner & $V_r/\sigma^2$ [95\% CI] & "
                                                          r"$R$ [95\% CI] & lower CI $\le 0.031$")
    if cv:
        head += r" & CV est.\ ($\pm$sd) & $n$ for CV"
    L = [rf"\begin{{tabular}}{{{cols}}}", r"\toprule", head + r" \\", r"\midrule"]
    yn = lambda x: "yes" if x else "no"
    for _, r in d.iterrows():
        vr = f"{num(r.Vr_over_sigma2)} [{num(r.ci_lo)}, {num(r.ci_hi)}]"
        ok = yn(r.ci_lo <= C2A)
        n_pool = f"{int(r.M):,}".replace(",", r"\,")
        if compact:
            part = lambda v: "--" if pd.isna(v) else num(v, 3)
            row = [f"{esc(r.dataset)} ({esc(r.learner)})", n_pool, binflag(r), nN(r), vr + ("" if r.ci_lo <= C2A else r"$^\dagger$"),
                   num(r.ratio), num(r.beta, 2), part(r.Vr_part_headline), part(r.clip_part_headline)]
        else:
            row = [esc(r.dataset), esc(r.learner), vr,
                   f"{num(r.ratio)} [{num(r.ratio_lo)}, {num(r.ratio_hi)}]", ok]
        if cv:
            row += [f"{num(r.vr_cv_labeled_mean)} ({num(r.vr_cv_labeled_sd)})", str(int(r.n_label_for_cv))]
        L.append(" & ".join(row) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(L) + "\n"


def main():
    a = args(__doc__)
    d = e2_with_clip(a.results)
    cv = all(c in d.columns for c in ["vr_cv_labeled_mean", "vr_cv_labeled_sd", "n_label_for_cv"])
    order = list(dict.fromkeys(d.dataset))
    low = d[~d.learner.isin(HIGH_CAP)]
    main_rows = low.loc[low.groupby("dataset").Vr_over_sigma2.idxmax()].set_index("dataset").loc[order].reset_index()
    full = d.sort_values("dataset", key=lambda s: s.map(order.index), kind="stable")
    os.makedirs(a.out, exist_ok=True)
    # 5 folds and 1000 bootstrap resamples are read from experiment-repo's scripts/audit_e2.py (B, oof), not from the CSV
    nb = int(d.dataset.nunique())
    lrn = ", ".join(esc(x) for x in dict.fromkeys(d.learner))
    has_n = main_rows[main_rows.n.notna()]
    over = ", ".join(esc(x) for x in has_n[has_n.clip_part_headline > has_n.Vr_part_headline].dataset)
    nonzero = ", ".join(esc(x) for x in has_n[has_n.clip_part_headline > 0].dataset)
    n_ok = int((main_rows.ci_lo <= C2A).sum())
    cap = (rf"Floor audit on the {nb} benchmark pools (asymptotic quantity; no coverage claim). $V_r/\sigma^2$ is the "
           r"out-of-fold (5-fold) MSE of the affine fit in $f$ divided by the MSE of the learner, minus one, on the whole pool; "
           r"$R=1/\sqrt{1+\max(V_r/\sigma^2,0)}$ is the $N\to\infty$ width ratio of the efficient interval to PPI++. "
           r"Brackets: 95\% percentile interval of a paired row bootstrap (1000 resamples; the pool is treated as a sample). "
           r"``bin.'' lists which of $Y$, $f$ are binary. "
           rf"Each row is the learner with the largest point estimate among the low-capacity ones (hgb, the high-capacity check, is not eligible); all learners ({lrn}) "
           r"are in the appendix table. "
           rf"The lower end of the $V_r/\sigma^2$ interval is at most 0.031 (so that $R\ge 0.985$ is not refuted) in {n_ok} of {len(main_rows)} rows"
           + ("." if n_ok == len(main_rows) else r"; the rows where it is not carry a $^\dagger$.") +
           r" The last three columns are population quantities of the pool for the row's learner (no sampling, no cost of learning), at the headline design $(n, N)$ of the study ($n/N$; the pools without a design have none): $\beta=\mathrm{Cov}(Y,f)/\mathrm{Var}(f)$; "
           r"the two parts are in units of $\sigma^2/n$: ``miscal.'' is the variance excess of unclipped PPI++ over the efficient estimator, $(V_r/\sigma^2)\,N/(n+N)$ with $V_r/\sigma^2$ set to 0 where negative; "
           r"``clip'' is the further excess of the shipped PPI++ ($\hat\lambda$ clipped to $[0,1]$) over unclipped PPI++, nonzero only where $\lambda^*=\beta N/(n+N)>1$"
           rf" (rows with a nonzero clip part: {nonzero}). The clip part exceeds the miscalibration part in: {over}. The two parts add in variance, not in width ratio.")
    open(os.path.join(a.out, "table1_caption.txt"), "w").write(cap + "\n")
    for name, t in [("table1_audit.tex", table(main_rows, cv, True)), ("table_a_e2_full.tex", table(full, cv, False))]:
        open(os.path.join(a.out, name), "w").write(t)
        print("wrote", os.path.join(a.out, name))


if __name__ == "__main__":
    main()
