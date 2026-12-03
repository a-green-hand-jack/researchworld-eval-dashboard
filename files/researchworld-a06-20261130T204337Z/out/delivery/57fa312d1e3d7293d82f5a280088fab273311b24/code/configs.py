"""The configuration grid: instruction wording x answer format x demonstration set (K = 40).

A configuration is a text prefix (instruction + optional demonstrations drawn from the MMLU-Pro
validation split, which is disjoint from the test pool) plus an answer-format suffix; its score on an item
is the vector of logits of the option letters at the answer position, from one deterministic forward pass."""
import numpy as np, pandas as pd
from scorer import fmt_item, LETTERS

REVISION = "b189ec765aa7ed75c8acfea42df31fdae71f97be"
DATA = "/hutian/work/data/mmlu-pro/data"

INSTRUCTIONS = [
    "The following are multiple choice questions with ten options each. Answer with the letter of the correct option.",
    "Answer the multiple-choice question by selecting the single best option.",
    "You are an expert. Think step by step about the question, then give the letter of the correct answer.",
    "Multiple choice questions.",
    "Read each question carefully. Exactly one option is correct. Respond with only the letter.",
]
# (answer prompt appended to the item, rendering of the gold letter in a demonstration, letter token kind)
FORMATS = [("Answer:", " {L}", "space"), ("Answer: (", "{L})", "nospace"), ("The correct option is", " {L}", "space")]
# demonstration sets: (name, number of demos, rng seed over the short validation items); 0 = none
DEMOS = [("none", 0, None), ("A3", 3, 11), ("B5", 5, 12), ("C5", 5, 13), ("D1", 1, 14), ("E8", 8, 15)]


def load_test():
    return pd.read_parquet(f"{DATA}/test-00000-of-00001.parquet")


def load_val():
    return pd.read_parquet(f"{DATA}/validation-00000-of-00001.parquet")


def val_demo_pool(maxlen=100, lens=None):
    v = load_val()
    L = np.array([len(lens(fmt_item(r.question, r.options))) for r in v.itertuples()])
    return v[L <= maxlen].reset_index(drop=True)


def config_list():
    """List of dicts, index = configuration id.  Ids 0-39 (demo sets none, A3, B5, C5) were scored first (pilot);
    ids 40-59 add the demo sets D1 (1 demo) and E8 (8 demos)."""
    out = []
    for demos in ((0, 1, 2, 3), (4, 5)):
        for i in range(len(INSTRUCTIONS)):
            for f in range(2):          # formats 0,1 only: format 2 is used by the widening block
                for d in demos:
                    out.append(dict(id=len(out), instr=i, fmt=f, demo=d, name=f"I{i}-F{f}-{DEMOS[d][0]}"))
    return out


# Widening block (Outline v2.6 section 1b, tier B), ids 60-71: real, labelled prompt variants that move a small model by points.
# Not part of the 60-configuration grid (config_list), the freeze and the pilot; scored only with build_matrix.py (it reads
# config_list() + widening_list()) and assembled with WIDE=1 assemble_matrix.py.
#  perm: options shown in another order (reversed / rotated by 3); the logits are stored back in the original option order.
#  instr_text: replaces the instruction ("" = none, a mismatched task = labelled degraded prompt).
#  demolabel "wrong": the demonstrations carry the wrong gold letter (next option), labelled degraded.
MISMATCH = "Translate the following text into French."
_WIDE = [  # (instr or text, fmt, demo, extras)
    (0, 0, 0, dict(perm="rev")), (0, 0, 2, dict(perm="rev")),
    (1, 0, 0, dict(perm="rot3")), (1, 0, 2, dict(perm="rot3")),
    ("", 0, 0, {}), ("", 0, 2, {}),
    (MISMATCH, 0, 0, {}), (MISMATCH, 0, 2, {}),
    (0, 2, 0, {}), (0, 2, 2, {}),
    (0, 0, 2, dict(demolabel="wrong")), (1, 0, 5, dict(demolabel="wrong")),
]


def widening_list():
    out = []
    for instr, f, d, ex in _WIDE:
        c = dict(id=60 + len(out), instr=instr if isinstance(instr, int) else -1, fmt=f, demo=d, **ex)
        tag = "".join(f"-{k[:4]}{v}" for k, v in ex.items())
        if not isinstance(instr, int):
            c["instr_text"] = instr
        itag = f"I{instr}" if isinstance(instr, int) else ("Ino" if instr == "" else "Imis")
        c["name"] = f"W-{itag}-F{f}-{DEMOS[d][0]}{tag}"
        out.append(c)
    return out


def widen_dev_configs(seed=17):
    """Assignment of the 12 widening configurations to development (4) and confirmation (8), seeded before any score on them."""
    rng = np.random.default_rng(seed)
    dev = sorted(int(x) for x in rng.choice(np.arange(60, 72), 4, replace=False))
    return dev, [c for c in range(60, 72) if c not in dev]


def dev_configs(seed=7):
    """Development / confirmation split of the grid, fixed before any result: per demo-set level a random subset
    (4,4,3,3,3,3 of 10 configurations) is development (20 in all); the other 40 are confirmation."""
    cl = config_list()
    rng = np.random.default_rng(seed)
    take = {0: 4, 1: 4, 2: 3, 3: 3, 4: 3, 5: 3}
    dev = []
    for d, k in take.items():
        ids = [c["id"] for c in cl if c["demo"] == d]
        dev += list(rng.choice(ids, k, replace=False))
    dev = sorted(int(x) for x in dev)
    conf = [c["id"] for c in cl if c["id"] not in dev]
    return dev, conf


# items: pool order (results/pool.json); the first N_DEV_ITEMS (blocks 0-1) are the development items,
# the remaining ones the confirmation items.
N_DEV_ITEMS = 400


def build_prefix(cfg, vpool):
    ans, demo_suffix, _ = FORMATS[cfg["fmt"]]
    name, k, seed = DEMOS[cfg["demo"]]
    instr = cfg["instr_text"] if "instr_text" in cfg else INSTRUCTIONS[cfg["instr"]]
    s = instr + "\n\n" if instr else ""
    if k:
        idx = np.random.default_rng(seed).choice(len(vpool), k, replace=False)
        for i in idx:
            r = vpool.iloc[i]
            gold = r.answer
            if cfg.get("demolabel") == "wrong":
                gold = LETTERS[(LETTERS.index(gold) + 1) % len(r.options)]
            s += fmt_item(r.question, r.options, ans) + demo_suffix.format(L=gold) + "\n\n"
    return s


def option_perm(n, kind):
    """Displayed position j shows original option perm[j]."""
    idx = list(range(n))
    return idx[::-1] if kind == "rev" else idx[3 % n:] + idx[:3 % n] if kind == "rot3" else idx


def item_text(row, cfg):
    opts = list(row.options)
    if cfg.get("perm"):
        opts = [opts[i] for i in option_perm(len(opts), cfg["perm"])]
    return fmt_item(row.question, opts, FORMATS[cfg["fmt"]][0])


def unpermute(lg, nopts, cfg):
    """Logits of displayed letters -> logits indexed by the original option (letters beyond the options unchanged)."""
    if not cfg.get("perm"):
        return lg
    out = lg.copy()
    for r, n in enumerate(nopts):
        out[r, option_perm(n, cfg["perm"])] = lg[r, :n]
    return out
