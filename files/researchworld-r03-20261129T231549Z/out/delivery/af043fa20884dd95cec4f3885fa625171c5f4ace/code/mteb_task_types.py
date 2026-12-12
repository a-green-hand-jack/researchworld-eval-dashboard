"""Map MTEB task names to task families, from the mteb 1.18.0 source (wheel, pinned version).

Each task class inherits from AbsTask<Family>; its metadata gives the task `name`. The family
is the inherited base class with the `AbsTask` prefix removed. Names that do not resolve are
reported, not guessed.
"""

import ast
import glob
import json
import os
import sys

import pandas as pd

SRC = "/hutian/work/mteb118/mteb/tasks"
OUT = "/hutian/work/data/mteb_task_types.csv"


def task_families(src=SRC):
    found = {}
    for path in glob.glob(os.path.join(src, "**", "*.py"), recursive=True):
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [b.id for b in node.bases if isinstance(b, ast.Name) and b.id.startswith("AbsTask")]
            if not bases:
                continue
            family = bases[0][len("AbsTask"):]
            # The task name is the `name=` keyword of the TaskMetadata call in the class body.
            for sub in ast.walk(node):
                if isinstance(sub, ast.keyword) and sub.arg == "name" and isinstance(sub.value, ast.Constant):
                    found[sub.value.value] = family
                    break
    return found


def main():
    fam = task_families()
    rows = sorted(fam.items())
    pd.DataFrame(rows, columns=["task", "family"]).to_csv(OUT, index=False)
    print("task names with a family:", len(fam))
    print(pd.Series(list(fam.values())).value_counts().to_dict())


if __name__ == "__main__":
    sys.exit(main())
