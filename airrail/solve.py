"""Solver adapters and independent primal checks."""

import math

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.special import expit

from .choice import offset, share_cap
from .model import build


def highs(m, seconds, gap):
    result = milp(
        -np.array(m.profit),
        integrality=m.integer,
        bounds=Bounds(0, m.upper),
        constraints=LinearConstraint(m.matrix(), m.low, m.high),
        options={"time_limit": seconds, "mip_rel_gap": gap},
    )
    status = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded"}.get(
        result.status, "error"
    )
    bound = getattr(result, "mip_dual_bound", None)
    return status, result.x, -bound if bound is not None else None, result.message


def gurobi(m, seconds, gap):
    import gurobipy as gp

    with gp.Env(empty=True) as env:
        env.setParam("OutputFlag", 0)
        env.start()
        with gp.Model("airrail", env=env) as model:
            model.Params.Threads = 2
            model.Params.TimeLimit = seconds
            model.Params.MIPGap = gap
            model.Params.NonConvex = 2
            model.Params.FeasibilityTol = 1e-9
            model.Params.IntFeasTol = 1e-9
            model.Params.FuncNonlinear = 1
            variables = model.addMVar(
                len(m.names),
                ub=m.upper,
                vtype=np.where(m.integer, "I", "C"),
                name=m.names,
            )
            model.setObjective(np.array(m.profit) @ variables, gp.GRB.MAXIMIZE)
            a = m.matrix().tocsr()
            lo, hi = np.array(m.low), np.array(m.high)
            for mask, sense, rhs in [
                (lo == hi, "=", lo),
                ((lo != hi) & np.isfinite(lo), ">", lo),
                ((lo != hi) & np.isfinite(hi), "<", hi),
            ]:
                if mask.any():
                    model.addMConstr(a[mask], variables, sense, rhs[mask])
            for t, (v, share, base, beta, limit) in enumerate(m.nonlinear):
                # Divide the logit denominator by the outside attraction for scaling.
                u = model.addVar(lb=base, ub=base + beta * limit, name=f"utility_{t}")
                e = model.addVar(
                    lb=math.exp(base), ub=math.exp(base + beta * limit), name=f"exp_{t}"
                )
                model.addConstr(u == base + beta * variables[v].item())
                model.addGenConstrExp(u, e)
                model.addQConstr(variables[share].item() * (1 + e) <= e)
            model.optimize()
            status = {
                2: "optimal",
                3: "infeasible",
                4: "infeasible_or_unbounded",
                5: "unbounded",
                9: "limit",
            }.get(model.Status, "stopped")
            return (
                status,
                variables.X if model.SolCount else None,
                model.ObjBound,
                f"Gurobi status {model.Status}",
            )


def check_solution(m, data, x, method, intervals, spacing):
    """Reject invalid incumbents even when a backend hits its time limit."""
    rows = m.matrix() @ x
    err = max(
        np.max(rows - m.high),
        np.max(m.low - rows),
        np.max(-x),
        np.max(x - m.upper),
        np.max(np.abs(x - np.rint(x)) * m.integer),
    )
    flights = {a: [int(round(x[f])) for f in fleet] for a, fleet in m.fleet.items()}
    paths = []
    revenue = 0
    correction = 0
    loads = dict.fromkeys(flights, 0.0)
    for p, (v, s, q) in zip(data["paths"], m.details):
        freq = min(sum(flights[tuple(a)]) for a in p["air"])
        delta = offset(p) + data["beta"] * freq
        cap = share_cap(delta, method, intervals, spacing) if freq else 0
        err = max(err, abs(x[v] - freq), x[s] - cap)
        # A tiny numerical excess in share can imply material revenue at high demand.
        share = float(np.clip(x[s], 0, cap))
        pax = share * q
        correction += (x[s] - share) * q * p["revenue"]
        revenue += pax * p["revenue"]
        for a in p["air"]:
            loads[tuple(a)] += pax
        paths.append(
            dict(
                od=p["od"],
                frequency=freq,
                passengers=pax,
                share=share,
                mnl_cap=float(expit(delta)) if freq else 0.0,
            )
        )
    for a, load in loads.items():
        err = max(err, load - np.dot(flights[a], data["seats"]))
    investments = {
        node: k + 1
        for node, levels in m.service.items()
        for k, z in enumerate(levels)
        if x[z] > 0.5
    }
    flight_cost = sum(
        np.dot(flights[tuple(leg["arc"])], leg["cost"]) for leg in data["legs"]
    )
    hub_cost = sum(data["levels"][k - 1][1] for k in investments.values())
    profit = float(revenue - flight_cost - hub_cost)
    if (
        not np.isfinite(x).all()
        or err > 1e-4
        or not math.isclose(
            profit + correction, float(x @ m.profit), rel_tol=1e-6, abs_tol=0.02
        )
    ):
        raise RuntimeError(f"Incumbent failed validation (max violation {err:.3g})")
    return dict(
        profit=profit,
        share_roundoff_adjustment=float(correction),
        revenue=float(revenue),
        flight_cost=float(flight_cost),
        transfer_cost=hub_cost,
        services=investments,
        flights=[
            dict(arc=a, by_type=f, passengers=loads[a]) for a, f in flights.items()
        ],
        paths=paths,
        max_violation=float(err),
    )


def solve(
    data,
    method="m",
    backend="highs",
    scale=1.0,
    intervals=20,
    spacing="slope",
    seconds=60,
    gap=1e-4,
    legacy=False,
):
    if (
        backend not in ("highs", "gurobi", "native")
        or not math.isfinite(seconds)
        or seconds <= 0
        or not 0 <= gap < 1
    ):
        raise ValueError("Invalid backend, time limit or relative gap")
    m = build(data, method, scale, intervals, spacing, backend == "native", legacy)
    run = highs if backend == "highs" else gurobi
    status, x, bound, message = run(m, seconds, gap)
    bound = (
        float(bound)
        if bound is not None and math.isfinite(bound) and abs(bound) < 1e99
        else None
    )
    result = dict(
        status=status,
        message=message,
        backend=backend,
        legacy=legacy,
        method=method,
        scale=scale,
        intervals=intervals,
        spacing=spacing,
        seconds=seconds,
        target_gap=gap,
        upper_bound=bound,
        solution=None,
        relative_gap=None,
    )
    if x is not None:
        sol = result["solution"] = check_solution(
            m, data, x, method, intervals, spacing
        )
        if bound is not None:
            result["relative_gap"] = max(0, bound - sol["profit"]) / max(
                1e-10, abs(sol["profit"])
            )
    return result
