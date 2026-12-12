"""Build the venue-size code supplement from an explicit release-file list."""

import argparse
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
LIMIT_BYTES = 100_000_000


def pack(manifest: Path, output: Path) -> None:
    entries: dict[str, Path] = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        rel = PurePosixPath(name)
        source = ROOT / rel
        if rel.as_posix() != name or rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"Expected a canonical release-relative path: {name}")
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"Missing file or symbolic link: {name}")
        if name in entries:
            raise ValueError(f"Duplicate path: {name}")
        with source.open("rb") as f:
            if f.readline(128) == b"version https://git-lfs.github.com/spec/v1\n":
                raise ValueError(f"Check out the actual Git LFS content: {name}")
        entries[name] = source
    if not entries:
        raise ValueError("An empty manifest is not a reproducibility package")

    with NamedTemporaryFile(dir=output.parent, suffix=".zip", delete=False) as f:
        candidate = Path(f.name)
    try:
        with ZipFile(candidate, "w") as archive:
            for name, source in sorted(entries.items()):
                info = ZipInfo(name)
                info.compress_type = ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (0o100755 if (source.stat().st_mode & 0o111) else 0o100644) << 16
                with source.open("rb") as src, archive.open(info, "w") as dst:
                    copyfileobj(src, dst)
        if candidate.stat().st_size > LIMIT_BYTES:
            raise ValueError(f"Archive exceeds {LIMIT_BYTES} bytes")
        candidate.replace(output)
    finally:
        candidate.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Explicit list of archive files relative to the release root")
    parser.add_argument("--output", type=Path, default=ROOT / "supplement.zip")
    args = parser.parse_args()
    pack(args.manifest, args.output)
