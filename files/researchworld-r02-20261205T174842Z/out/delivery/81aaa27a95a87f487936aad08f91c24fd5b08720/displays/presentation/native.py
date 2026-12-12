"""Read analysis-owned CSV evidence without any statistical recomputation."""

from collections import Counter
from csv import DictReader
from dataclasses import dataclass
from hashlib import file_digest
import json
from pathlib import Path

from .common import Interval


POLICY_KEY = ("world", "n_cal", "method", "beta", "rho_design", "rho_eval")
NOMINAL_KEY = ("world", "n_cal", "method", "comparator", "beta", "rho_eval")
ATTAINED_KEY = ("world", "n_cal", "method", "rho_eval", "target")
MATCHED_KEY = ("world", "n_cal", "method", "comparator", "target", "rho_eval")
RANK_KEY = ("world", "n_cal", "method", "beta", "rho_eval", "face")
REALIZED_KEY = ("world", "n_cal", "method", "beta", "rho_eval")
SHIFT_AUDIT_KEY = ("world", "n_cal", "method", "beta", "rho_design", "target")
MC_KEY = (*POLICY_KEY, "varied", "low_size", "high_size")
ORACLE_GAP_KEY = ("world", "n_per_measure_face", "rho_eval", "target")
ORACLE_KEY = (*ORACLE_GAP_KEY, "oracle")
ORACLE_CHECK_KEY = ("world", "rho_eval", "target", "oracle", "coarse_rule")
ORACLE_FACE_KEY = ("world", "n_per_measure_face", "face", "target")
ORACLE_ANALYTIC_KEY = ("rho_eval", "target")
NATIVE_METHOD = {"raw_union": "weighted_raw", "offset_union": "weighted_offset",
                 "count_aware": "rank_lattice"}
INVARIANT = frozenset({"strict", "pooled_density", "pooled_tv", "two_stage"})
WORLDS = ("weak_diffuse", "weak_concentrated", "strong_diffuse", "strong_concentrated",
          "mix_diffuse", "mix_concentrated")


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Record:
    source: Path
    line: int
    fields: dict[str, str]

    def raw(self, name):
        try:
            return self.fields[name].strip()
        except KeyError as exc:
            raise ValueError(f"{self.source}:{self.line}: missing column {name!r}") from exc

    def number(self, name):
        val = self.raw(name)
        try:
            return float(val) if val else None
        except ValueError as exc:
            raise ValueError(f"{self.source}:{self.line}: invalid numeric {name}={val!r}") from exc

    def flag(self, name):
        v = self.raw(name)
        if v in ("True", "False", ""):
            return None if not v else v == "True"
        raise ValueError(f"{self.source}:{self.line}: invalid flag {name}={v!r}")

    def interval(self, name):
        try:
            return Interval(self.number(name), self.number(f"{name}_lo"), self.number(f"{name}_hi"))
        except ValueError as exc:
            raise ValueError(f"{self.source}:{self.line}: {name}: {exc}") from exc


class Table:
    """Unique-key table; unknown keys and malformed rows fail rather than join silently."""

    def __init__(self, path, cols):
        self.path = Path(path)
        self.cols = tuple(cols)
        self.rows = {}
        with self.path.open(encoding="utf-8", newline="") as stream:
            reader = DictReader(stream)
            names = reader.fieldnames or []
            if len(names) != len(set(names)) or not set(self.cols) <= set(names):
                raise ValueError(f"{self.path}: invalid header for key {self.cols!r}")
            for fields in reader:
                line = reader.line_num
                if None in fields or any(value is None for value in fields.values()):
                    raise ValueError(f"{self.path}:{line}: CSV row has invalid width")
                record = Record(self.path, line, fields)
                key = tuple(record.raw(c) for c in self.cols)
                if not all(key) or key in self.rows:
                    raise ValueError(f"{self.path}:{line}: blank or duplicate key {key!r}")
                self.rows[key] = record
        if not self.rows:
            raise ValueError(f"{self.path}: empty evidence table")

    def select(self, *values):
        key = tuple(map(str, values))
        try:
            return self.rows[key]
        except KeyError as exc:
            raise ValueError(f"{self.path}: no row {dict(zip(self.cols, key, strict=True))!r}") from exc

    def provenance(self):
        families = Counter(r.fields["interval_family"] for r in self.rows.values()
                           if "interval_family" in r.fields)
        return {"path": self.path.as_posix(), "key": self.cols, "rows": len(self.rows),
                "sha256": sha256(self.path), "interval_family_rows": dict(families)}


class Stage:
    """Read only content-addressed evidence artifacts from completed stages."""

    def __init__(self, directory, *, oracle=False):
        self.directory = Path(directory)
        self.path = self.directory / "complete.json"
        self.marker = json.loads(self.path.read_text(encoding="utf-8"))
        if oracle:
            if set(self.marker.get("worlds", ())) != set(WORLDS):
                raise ValueError(f"{self.path}: expected completed six-world oracle run")
        elif (self.marker.get("phase") != "main"
              or set(self.marker.get("world_reps", {})) != set(WORLDS)):
            raise ValueError(f"{self.path}: expected completed six-world production run (not smoke)")
        self.used = {}

    def table(self, name, keys):
        if name not in self.marker["files"]:
            raise ValueError(f"{self.path}: no completed output named {name!r}")
        file = self.directory / name
        expected = self.marker["files"][name]
        if file.stat().st_size != expected["bytes"] or sha256(file) != expected["sha256"]:
            raise ValueError(f"{file}: size or digest disagrees with completion marker")
        table = Table(file, keys)
        self.used[name] = table.provenance()
        return table

    def provenance(self):
        return {"marker": self.path.as_posix(), "sha256": sha256(self.path), "tables": self.used}


def select_policy(table, world, n_cal, method, beta, design, evaluate):
    return table.select(world, n_cal, NATIVE_METHOD.get(method, method), beta,
                        -1 if method in INVARIANT else design, evaluate)
