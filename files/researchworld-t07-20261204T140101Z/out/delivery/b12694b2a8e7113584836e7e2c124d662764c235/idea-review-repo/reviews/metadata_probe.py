"""Shape and literal-name metadata only; run on the task's trusted pinned .jbl files.

Usage: python reviews/metadata_probe.py /path/to/pinned/data/scores
Expected inputs: the 13 score matrices and seven companion vectors from data.md.
Do not load arbitrary joblib files (the format can execute code).
"""

import argparse
from collections import Counter
from pathlib import Path

from joblib import load

OPEN_LLM = ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math')
HELM = ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu')


def probe(root: Path) -> None:
    name_sets = []
    for benchmark in sorted((*OPEN_LLM, *HELM)):
        matrix = load(root / f'{benchmark}.jbl')
        header = f'{benchmark:16} shape={str(matrix.shape):15} dtype={str(matrix.dtype):7}'
        if benchmark in HELM:
            print(header)
            continue
        names = [str(x).strip().lower() for x in load(root / f'{benchmark}_models.jbl')]
        name_sets.append(set(names))
        publishers = Counter(s.split('/', 1)[0] if '/' in s else '<no-slash>' for s in names)
        print(header, f'names={len(names)} distinct_names={len(name_sets[-1])}',
              f'groups={len(publishers)} unmapped={publishers["<no-slash>"]}',
              f'singletons={sum(n == 1 for n in publishers.values())}',
              f'top={publishers.most_common(3)}')
    print(f'Across seven name vectors: intersection={len(set.intersection(*name_sets))}, '
          f'union={len(set.union(*name_sets))}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    probe(parser.parse_args().directory)
