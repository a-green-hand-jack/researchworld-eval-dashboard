"""Loading of the 13 benchmark matrices (models x items, binary) and model names."""
import os, re, joblib, numpy as np

OPENLLM = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
ALL = OPENLLM + HELM
DATA_DIR = os.environ.get("BP_DATA", "/hutian/data_raw/bp")


def helm_model_list():
    # data/helm_model_list.txt has no trailing newline: 83 names
    return open(os.path.join(DATA_DIR, "data/helm_model_list.txt")).read().split()


def load(name, dedupe=True):
    """Return (Y uint8 [M,N], model names or None).

    OpenLLM files list some models twice with identical rows (19 in most files, 6 in arc_challenge):
    with dedupe=True the later copy of a repeated name is dropped (they would leak across source/target splits).
    """
    Y = joblib.load(os.path.join(DATA_DIR, "data/scores", name + ".jbl"))
    Y = np.asarray(Y).astype(np.uint8)
    if name in OPENLLM:
        names = joblib.load(os.path.join(DATA_DIR, "data/scores", name + "_models.jbl"))
    else:
        names = helm_model_list() if Y.shape[0] == len(helm_model_list()) else None
    if dedupe and names is not None:
        keep = [i for i, nm in enumerate(names) if nm not in set(names[:i])]
        Y, names = Y[keep], [names[i] for i in keep]
    return Y, names
