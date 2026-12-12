"""Fetch only pinned aggregate score tables and metadata; no evaluation items."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HELM = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
HF = 'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/'
FILES = {
    'helm_summary.json': (HELM + 'summary.json', 'd4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e'),
    'helm_subjects.json': (HELM + 'groups/json/mmlu_subjects_accuracy.json', '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b'),
    'helm_overall.json': (HELM + 'groups/json/mmlu_mmlu.json', 'f2242d447fb7ef7991ee2443683ef73c829b3a8ee3be2373a9acf6829bf29c7d'),
    'openllm.parquet': (HF + 'data/train-00000-of-00001.parquet', 'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
    'mmlu_card.md': ('https://huggingface.co/datasets/cais/mmlu/resolve/c30699e8356da336a370243923dbaf21066bb9fe/README.md', '665eef35ecd8a89037c1e4f1e1a0d7fd4c154edc04c81cea5634ace2d3e96953'),
}


def verify(root):
    for name, (_, expected) in FILES.items():
        got = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if got != expected:
            raise ValueError(f'{name}: expected SHA-256 {expected}, got {got}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    args = p.parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    for name, (url, _) in FILES.items():
        dest = args.root / name
        if not dest.exists():
            temp = dest.with_suffix(dest.suffix + '.download')
            subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location', '--retry', '2', '--max-time', '60', '-o', str(temp), url], check=True)
            temp.rename(dest)
    verify(args.root)
    print('Verified pinned inputs')


if __name__ == '__main__':
    main()
