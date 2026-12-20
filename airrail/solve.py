"""Build and solve the air–rail network design problem with Gurobi."""

import hashlib
import math
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

import gurobipy as gp
from gurobipy import GRB

from .demo import round_trip
from .inputs import load_network
from .model import FORMULATIONS, populate

BASELINE = tomllib.loads(Path(__file__).with_name("baseline.toml").read_text("utf-8"))
FIELDS = ("NumVars", "NumBinVars", "NumConstrs", "NumQConstrs", "NumGenConstrs")


def verify_files(root, digests):
    for name, expected in digests.items():
        f = root / name
        if not f.is_file():
            raise FileNotFoundError(f"Missing reference input: {name}")
        with f.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"File differs from the reference snapshot: {name}")


def inspect_model(model, ref):
    counts = {key: getattr(model, key) for key in FIELDS}
    fingerprint = f"{model.Fingerprint & 0xFFFFFFFF:08x}"
    report = dict(counts=counts, fingerprint=fingerprint)
    if ref is not None:
        if list(counts.values()) != ref["counts"] or fingerprint != ref["fingerprint"]:
            raise ValueError(
                f"Model mismatch before optimization: {report}. Check the reference environment."
            )
        report["matches_reference"] = True
    return report


def verify_export(model, ref):
    """Compare complete row and column exports, normalizing only line endings."""
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "network.lp"
        model.write(str(target))
        digest = hashlib.sha256(target.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != ref["lp_sha256"]:
        raise ValueError(
            "LP export differs from the reference. Check Gurobi version and platform."
        )
    return digest


def finite(value):
    return value if math.isfinite(value) and abs(value) < GRB.INFINITY else None


def outcome(model):
    status = {
        GRB.OPTIMAL: "optimal",
        GRB.TIME_LIMIT: "time_limit",
        GRB.INFEASIBLE: "infeasible",
        GRB.UNBOUNDED: "unbounded",
        GRB.INF_OR_UNBD: "infeasible_or_unbounded",
    }.get(model.Status, "stopped")
    result = dict(
        status=status,
        status_code=model.Status,
        solutions=model.SolCount,
        runtime_seconds=model.Runtime,
        incumbent=None,
        relative_gap=None,
        upper_bound=None,
    )
    try:
        result["upper_bound"] = finite(model.ObjBound)
    except (gp.GurobiError, AttributeError):
        pass  # No bound is available for some early termination states.
    if model.SolCount:
        result.update(incumbent=model.ObjVal, relative_gap=finite(model.MIPGap))
    return result


def run(
    method,
    root=None,
    *,
    check=False,
    verify_lp=False,
    seconds=None,
    threads=None,
    solution=None,
):
    """Use the two-city example if root is None, otherwise verify the private instance."""
    defaults = BASELINE["models"][method]
    if root is None:
        if verify_lp:
            raise ValueError("LP comparison requires the 21-city inputs.")
        data = round_trip()
    else:
        verify_files(root, BASELINE["inputs"])
        data = load_network(root, method)
    name = "non-convex-model" if method == "m" else "MR_piecewise_linear"
    with gp.Env(empty=True) as env:
        env.setParam("OutputFlag", 0)
        env.start()
        with gp.Model(name, env=env) as model:
            populate(model, data, method)
            report = inspect_model(model, defaults if root is not None else None)
            report.update(
                method=method,
                source=Path(FORMULATIONS[method].__file__).name,
                instance="demo" if root is None else "CD",
                gurobi=gp.gurobi.version(),
            )
            if verify_lp:
                report["lp_sha256"] = verify_export(model, defaults)
            if check:
                return dict(report, status="built")
            if seconds is None:
                seconds = defaults.get("seconds") if root is not None else 30
            if threads is None:
                threads = defaults["threads"] if root is not None else 1
            model.Params.Threads = threads
            if seconds is not None:
                model.Params.TimeLimit = seconds
            report.update(threads=threads, time_limit=seconds)
            model.optimize()
            report.update(outcome(model))
            if model.SolCount and solution:
                solution.parent.mkdir(parents=True, exist_ok=True)
                model.write(str(solution))
            return report
