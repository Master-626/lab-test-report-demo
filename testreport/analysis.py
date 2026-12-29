"""Point-based yield and bilateral process capability."""

from dataclasses import asdict, dataclass
from hashlib import sha256

import numpy as np

from .cleaning import Issue, Log, Point, clean, inputs
from .specs import Limit, load_limits


def statistics(values, lsl, usl):
    a = np.asarray(values, dtype=float)
    n = len(a)
    mean = float(a.mean()) if n else None
    sigma = float(a.std(ddof=1)) if n > 1 else None
    cp = cpk = None
    if sigma and a.min() != a.max():
        cp = (usl - lsl) / (6 * sigma)
        cpk = min(usl - mean, mean - lsl) / (3 * sigma)
    elif n > 1:
        sigma = 0.0
    return {
        "mean": mean,
        "sigma": sigma,
        "min": float(a.min()) if n else None,
        "max": float(a.max()) if n else None,
        "cp": cp,
        "cpk": cpk,
    }


def counts(points):
    passed = sum(p.status == "PASS" for p in points)
    failed = sum(p.status == "FAIL" for p in points)
    n = passed + failed
    return {
        "n": n,
        "passed": passed,
        "failed": failed,
        "yield_pct": 100 * passed / n if n else None,
        "status": "FAIL" if failed else "PASS" if passed else "N/A",
    }


@dataclass
class Result:
    run_id: str
    limits: list[Limit]
    points: list[Point]
    logs: list[Log]
    issues: list[Issue]
    summary: list[dict]
    overall: dict

    @property
    def failures(self):
        return [p for p in self.points if p.status == "FAIL"]

    def total(self, key):
        return sum(getattr(log, key) for log in self.logs)

    def json_data(self):
        return {
            "run_id": self.run_id,
            "overall": self.overall,
            "summary": self.summary,
            "out_of_spec": [asdict(p) for p in self.failures],
            "cleaning_log": [asdict(log) for log in self.logs],
            "method": {
                "ddof": 1,
                "cp": "(USL-LSL)/(6*s)",
                "cpk": "min(USL-mean, mean-LSL)/(3*s)",
                "yield_pct": "100*PASS/(PASS+FAIL)",
            },
        }


def analyze(input_path, spec_path):
    limits = load_limits(spec_path)
    files = inputs(input_path, spec_path)
    points, logs, issues = clean(files, limits)
    overall = counts(points)
    if not overall["n"]:
        raise ValueError("没有测量点落入规格范围，请检查频率单位与频段")
    overall.update(retained=len(points), unrated=len(points) - overall["n"], files=len(files))
    tested = {p.parameter for p in points}
    limits = [s for s in limits if s.parameter in tested]
    summary = []
    for limit in limits:
        group = [p for p in points if p.spec_id == limit.key]
        stats = statistics([p.value for p in group], limit.lsl, limit.usl)
        summary.append(dict(spec_id=limit.key, **asdict(limit), **counts(group), **stats))
    digest = sha256(repr(limits).encode())
    for path in files:
        digest.update(path.name.encode())
        digest.update(sha256(path.read_bytes()).digest())
    return Result(digest.hexdigest()[:8].upper(), limits, points, logs, issues, summary, overall)
