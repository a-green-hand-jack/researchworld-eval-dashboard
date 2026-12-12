"""Assemble the real response matrix from shard files and define pools / split."""
import glob, json, numpy as np, pandas as pd

def load_matrix(pattern, cfgfile, datadir="/hutian/work/mmlu_pro/data"):
    cfg = json.load(open(cfgfile))["configs"]
    files = sorted(glob.glob(pattern), key=lambda f: int(f.split("_")[-1].split(".")[0]))
    parts = [np.load(f) for f in files]
    S = np.concatenate([p["scores"] for p in parts], axis=1).astype(np.float32)   # [K, items, 10]
    ans = np.concatenate([p["answer"] for p in parts]); qid = np.concatenate([p["qid"] for p in parts])
    R = (S.argmax(-1) == ans[None, :]).astype(np.int8)
    d = pd.read_parquet(f"{datadir}/test-00000-of-00001.parquet").set_index("question_id")
    cat = d.loc[qid, "category"].values
    return R, S, cfg, qid, cat

def pools(cfg):
    names = [c["name"] for c in cfg]
    A = [i for i, c in enumerate(cfg) if c["pool"] == "A" and c["prefix"] == "p0"]
    B = [i for i, c in enumerate(cfg) if c["pool"] == "B"]
    C = [i for i, c in enumerate(cfg) if c["pool"] == "A" and c["prefix"] != "p0"]
    return dict(A=np.array(A), B=np.array(B), C=np.array(C))

def features(cfg, idx, kind):
    """unit-norm config features for the adaptive proposal: pool A one-hot(instruction, cue); pool B tf-idf of the instruction text."""
    if kind == "A":
        ins = sorted({c["name"].split("_")[1] for c in (cfg[i] for i in idx)}); cue = sorted({c["name"].split("_")[2] for c in (cfg[i] for i in idx)})
        F = np.zeros((len(idx), len(ins) + len(cue)))
        for r, i in enumerate(idx):
            _, a, b = cfg[i]["name"].split("_")
            F[r, ins.index(a)] = 1; F[r, len(ins) + cue.index(b)] = 1
    else:
        from sklearn.feature_extraction.text import TfidfVectorizer
        txt = [cfg[i]["suffix"].split("<|im_end|>")[0] for i in idx]
        F = TfidfVectorizer().fit_transform(txt).toarray()
    return F / np.maximum(np.linalg.norm(F, axis=1, keepdims=True), 1e-9)
