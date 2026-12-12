"""Anchor for the P3 adaptivity test: phi, psi and an effective transfer rate measured on the cached real matrix (1000 questions x 97 configs).
Parents/children are configs of the same generator (Ti, Tf, P, D) among the 24 completed per generator. Two pair sets:
  `all`      every ordered pair (parent a, child b): the generators draw configs independently, so a pair differs by a whole new draw;
  `one_edit` ordered pairs that differ by exactly one edit: Ti/Tf: exactly one of the five fields (role, task, output phrase [parsed from the system prompt with the lists of make_configs.py],
             answer style, answer prefix) differs; D: the 3-demo sets share exactly 2 demos (one demo swapped; order ignored); P (free paraphrases) has no one-edit pairs.
Per generator, pair set and random half-split of the 1000 questions (S = search half, H = the other half; --splits splits, default 200):
  phi_hat = P(child right | parent wrong) on S, psi_hat = P(child wrong | parent right) on S (means over pairs);
  accepted pairs = child strictly more accurate than parent on S (what a hill climb accepts from that parent): gain_S, gain_H = child minus parent accuracy on S, H (means over accepted pairs),
  rho_eff = mean(gain_H) / mean(gain_S) (1 = the whole S gain shows up on the disjoint half, 0 = none). rho_eff is the transfer of an ACCEPTED edit including accepted noise;
  it is not the generator's rho (the real pool has no difficulty types), and with few pairs its split-to-split range is wide.
Columns: gen, pairs, n_pairs, n_configs, splits, then each statistic with `_lo`/`_hi` = 2.5/97.5 percentiles over splits (a split-to-split range; the config set and the pool are fixed).
Usage: p3_anchor.py POOL_MATRIX.npz CONFIGS.json OUT.csv [--splits 200]"""
import sys, json, itertools, numpy as np, pandas as pd
ROLE = ["", "You are a helpful assistant. ", "You are an expert exam taker. ", "You are a knowledgeable professor. ", "You are a careful student. ", "You are a precise reasoning engine. "]
TASK = ["Answer the multiple-choice question", "Select the correct option for the question below", "Choose the best answer to the question", "Read the question and pick the right option",
        "Solve the following multiple-choice problem", "Identify the correct answer to the question"]
OUT = ["with the letter of the correct option only.", "by giving only the letter of your choice.", "and reply with just the option letter.", "and output a single letter.",
       "; respond with the letter alone, no explanation.", "and state only the letter of the answer."]
z = np.load(sys.argv[1], allow_pickle=True); X = z["X"].astype(bool); gen = z["gen"].astype(str); names = list(z["names"].astype(str)); out = sys.argv[3]
cfg = {c["name"]: c for c in json.load(open(sys.argv[2]))}
ns = int(sys.argv[sys.argv.index("--splits") + 1]) if "--splits" in sys.argv else 200


def fields(c):
    s = c["system"]; r = next((i for i, x in enumerate(ROLE) if x and s.startswith(x)), 0 if not any(x and s.startswith(x) for x in ROLE) else None)
    rest = s[len(ROLE[r]):] if r else s
    t = next((i for i, x in enumerate(TASK) if rest.startswith(x)), None); o = next((i for i, x in enumerate(OUT) if rest.endswith(x)), None)
    return (r, t, o, c["style"], c["ans"])


def one_edit(g, ia, ib):
    a, b = cfg[names[ia]], cfg[names[ib]]
    if g == "D": return len(set(a["demos"]) & set(b["demos"])) == 2 and len(set(a["demos"])) == 3 and len(set(b["demos"])) == 3
    if g in ("Ti", "Tf"):
        fa, fb = fields(a), fields(b)
        return None not in fa and None not in fb and sum(x != y for x, y in zip(fa, fb)) == 1
    return False


rng = np.random.default_rng(0); rows = []
for g in ["Ti", "Tf", "P", "D"]:
    idx = [i for i in range(len(names)) if gen[i] == g]; K = len(idx); Xg = X[:, idx]
    allp = ~np.eye(K, dtype=bool)
    oe = np.zeros((K, K), dtype=bool)
    for a, b in itertools.permutations(range(K), 2): oe[a, b] = one_edit(g, idx[a], idx[b])
    for label, P in (("all", allp), ("one_edit", oe)):
        if P.sum() == 0: rows.append(dict(gen=g, pairs=label, n_pairs=0, n_configs=K, splits=0)); continue
        res = []
        for s in range(ns):
            perm = rng.permutation(X.shape[0]); S, H = perm[: len(perm) // 2], perm[len(perm) // 2:]
            r = Xg[S].astype(float); w = 1 - r; aS = r.mean(0); aH = Xg[H].mean(0)
            fix = (w.T @ r) / np.maximum(w.sum(0)[:, None], 1); brk = (r.T @ w) / np.maximum(r.sum(0)[:, None], 1)
            gS = aS[None, :] - aS[:, None]; gH = aH[None, :] - aH[:, None]; acc = (gS > 1e-12) & P
            res.append(dict(phi_hat=fix[P].mean(), psi_hat=brk[P].mean(), n_accepted=int(acc.sum()), gain_S=gS[acc].mean() if acc.any() else np.nan, gain_H=gH[acc].mean() if acc.any() else np.nan,
                            rho_eff=gH[acc].sum() / gS[acc].sum() if acc.any() else np.nan))
        R = pd.DataFrame(res); row = dict(gen=g, pairs=label, n_pairs=int(P.sum()), n_configs=K, splits=ns)
        for c in R.columns: row[c] = R[c].mean(); row[c + "_lo"] = R[c].quantile(.025); row[c + "_hi"] = R[c].quantile(.975)
        rows.append(row)
D = pd.DataFrame(rows); D.to_csv(out, index=False); pd.set_option("display.width", 250); print(D.round(3).to_string())
