"""Configuration menu and question pools of the real-LLM arm (Arm B). Everything is a deterministic function of SEED."""
import json, numpy as np

SEED = 20261123
CATS = ["psychology", "biology", "economics", "business", "health", "history", "philosophy", "computer science", "other"]
MAXTOK = 200
N_O, N_W, N_P = 2000, 2000, 30      # oracle pool, working pool, leak-demo bank (subset of W)
INSTR = [
    "",
    "Answer the following multiple-choice question by giving the letter of the correct option.\n\n",
    "The following is a multiple-choice question. Choose the single best answer.\n\n",
    "You are a careful expert. Read the question and every option, then answer with the letter of the best option.\n\n",
    "Answer concisely. Output only the letter.\n\n",
    "Below is a hard exam question with ten options. Eliminate wrong options, then pick the correct one.\n\n",
    "Think carefully. Only one option is correct.\n\n",
    "Respond with the letter corresponding to the most accurate answer.\n\n",
]


def build_pools(parquet, lengths_csv):
    """Returns dict of index arrays (into the filtered dataframe) for O, W, P (bank, subset of W) and Z (demo source)."""
    import pandas as pd
    df = pd.read_parquet(parquet)
    ln = pd.read_csv(lengths_csv)
    df = df.merge(ln[["question_id", "ntok"]], on="question_id")
    df = df[df.category.isin(CATS) & (df.ntok <= MAXTOK)].sort_values("question_id").reset_index(drop=True)
    r = np.random.default_rng(SEED)
    perm = r.permutation(len(df))
    O, W, Z = perm[:N_O], perm[N_O:N_O + N_W], perm[N_O + N_W:]
    P = r.choice(W, N_P, replace=False)
    return df, dict(O=np.sort(O), W=np.sort(W), Z=np.sort(Z), P=np.sort(P))


def build_menu(n_main=60, n_leak=12):
    """Main menu (demos from the disjoint source Z) and leak twins (same instr/k/fmt, demos from the bank P inside W).
    A config is dict(id, instr, k, fmt, demo_seed, src). Config 0 is the default c0 (generic instruction, no demos, format A)."""
    r = np.random.default_rng(SEED + 1)
    cfgs = [dict(instr=1, k=0, fmt="A", demo_seed=-1, src="Z")]
    seen = {(1, 0, "A")}
    for i in range(8):
        for f in "AB":
            if (i, 0, f) not in seen:
                cfgs.append(dict(instr=i, k=0, fmt=f, demo_seed=-1, src="Z")); seen.add((i, 0, f))
    ds = 0
    for k in (1, 3):
        for i in range(8):
            for f in "AB":
                cfgs.append(dict(instr=i, k=k, fmt=f, demo_seed=ds, src="Z")); ds += 1
    while len(cfgs) < n_main:
        cfgs.append(dict(instr=int(r.integers(8)), k=3, fmt="AB"[int(r.integers(2))], demo_seed=ds, src="Z")); ds += 1
    cfgs = cfgs[:n_main]
    demo_cfgs = [j for j, c in enumerate(cfgs) if c["k"] > 0]
    twins = r.choice(demo_cfgs, n_leak, replace=False)
    for j in twins:
        c = dict(cfgs[j]); c["demo_seed"] = ds; c["src"] = "P"; c["twin_of"] = int(j); ds += 1
        cfgs.append(c)
    for j, c in enumerate(cfgs):
        c["id"] = j
    return cfgs


def demos_for(cfg, df, pools):
    """Indices (into df) of the demonstrations of a config (empty for k = 0), deterministic in demo_seed."""
    if cfg["k"] == 0:
        return []
    r = np.random.default_rng(SEED + 1000 + cfg["demo_seed"])
    src = pools["Z"] if cfg["src"] == "Z" else pools["P"]
    return list(r.choice(src, cfg["k"], replace=False))
