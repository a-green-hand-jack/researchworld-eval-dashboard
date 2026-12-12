"""Run BibTeX against a temporary, syntax-repaired copy of references.bib."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    *options, job_name = sys.argv[1:]
    job = Path(job_name).resolve()
    if job.suffix == ".aux":
        job = job.with_suffix("")
    source = Path(__file__).with_name("references.bib")
    bibliography = source.read_text(encoding="utf-8")
    # Some fields already end in a comma before a second standalone comma.
    # Keep standalone commas that are the only separator and leave fields intact.
    bibliography = re.sub(r"(,[ \t]*\n)[ \t]*,[ \t]*\n", r"\1", bibliography)

    with tempfile.TemporaryDirectory(prefix="exp-bench-bibtex-") as directory:
        work = Path(directory)
        (work / source.name).write_text(bibliography, encoding="utf-8")
        shutil.copyfile(f"{job}.aux", work / f"{job.name}.aux")
        env = {**os.environ, "BIBINPUTS": f"{work}{os.pathsep}"}
        result = subprocess.run(
            ["bibtex", *options, job.name], cwd=work, env=env, check=False
        )
        for suffix in (".bbl", ".blg"):
            output = work / f"{job.name}{suffix}"
            if output.is_file():
                shutil.copyfile(output, f"{job}{suffix}")
        return result.returncode


if __name__ == "__main__":
    sys.exit(main())
