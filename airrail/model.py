"""Shared network constraints for Gurobi and SciPy/HiGHS."""

from collections import defaultdict
from math import isfinite

import numpy as np
from scipy.sparse import coo_matrix

from .choice import offset, share_cap


class Program:
    """Sparse rows use pairs of (column index, coefficient). Costs are profits."""

    def __init__(self):
        self.names = []
        self.upper = []
        self.integer = []
        self.profit = []
        self.rows = []
        self.low = []
        self.high = []
        self.nonlinear = []

    def var(self, name, upper=1, profit=0, integer=True):
        self.names.append(name)
        self.upper.append(upper)
        self.profit.append(profit)
        self.integer.append(integer)
        return len(self.names) - 1

    def row(self, terms, low=-np.inf, high=np.inf):
        self.rows.append(list(terms))
        self.low.append(low)
        self.high.append(high)

    def equal(self, terms, value=0):
        self.row(terms, value, value)

    def matrix(self):
        r, c, v = zip(*((i, j, a) for i, row in enumerate(self.rows) for j, a in row))
        return coo_matrix((v, (r, c)), shape=(len(self.rows), len(self.names))).tocsc()


def validate(data):
    def positive(x):
        return isfinite(x) and x > 0

    seats = data["seats"]
    limit = data["max_frequency"]
    if (
        not seats
        or not all(map(positive, seats))
        or type(limit) is not int
        or limit < 1
    ):
        raise ValueError("Invalid seat capacities or frequency bound")
    if not isfinite(data["beta"]) or data["beta"] < 0:
        raise ValueError("Invalid frequency coefficient")
    if not data["levels"] or any(
        not positive(q) or not positive(c) for q, c in data["levels"]
    ):
        raise ValueError("Invalid service levels")
    arcs = set()
    for leg in data["legs"]:
        i, j = leg["arc"]
        if i == j or (i, j) in arcs or type(leg["candidate"]) is not bool:
            raise ValueError(f"Invalid or duplicate arc {i, j}")
        arcs.add((i, j))
        if len(leg["cost"]) != len(seats) or not all(map(positive, leg["cost"])):
            raise ValueError("Provide one positive operating cost per aircraft type")
    seen = set()
    if not arcs or not data["paths"]:
        raise ValueError("Empty scenario")
    for path in data["paths"]:
        i, j = path["od"]
        if i == j or (i, j) in seen or type(path["candidate"]) is not bool:
            raise ValueError("Expected one focal itinerary per distinct OD")
        seen.add((i, j))
        air = list(map(tuple, path["air"]))
        if len(air) not in (1, 2) or not set(air) <= arcs:
            raise ValueError(f"Missing or invalid flight legs for {i, j}")
        if len(air) == 2 and (
            air[0][0] != i or air[0][1] != air[1][0] or air[1][1] != j
        ):
            raise ValueError("Disconnected flight itinerary")
        if len(air) == 1 and air[0][0] != i and air[0][1] != j:
            raise ValueError("No OD endpoint on flight")
        if not positive(path["demand"]) or not positive(path["revenue"]):
            raise ValueError("Demand and airline fare must be positive")
        if not path["outside"] or not all(
            map(isfinite, [path["utility"], *path["outside"]])
        ):
            raise ValueError("Invalid utility")


def add_choice(
    m, index, frequency, share, path, data, method, intervals, spacing, native
):
    base, beta = offset(path), data["beta"]
    limit = data["max_frequency"]
    if native:
        m.nonlinear.append((frequency, share, base, beta, limit))
        return
    # The minimum of integer leg frequencies lies on {0,...,limit}.
    # Project the MNL or PWL share constraint onto these feasible frequencies.
    caps = share_cap(base + beta * np.arange(limit + 1), method, intervals, spacing)
    if limit == 1:
        m.row([(share, 1), (frequency, -caps[1])], high=0)
        return
    choose = [m.var(f"pick_{index}_{k}") for k in range(1, limit + 1)]
    m.row([(v, 1) for v in choose], high=1)
    m.equal([(frequency, -1)] + [(v, k) for k, v in enumerate(choose, 1)])
    m.row([(share, 1)] + [(v, -caps[k]) for k, v in enumerate(choose, 1)], high=0)


def build(
    data, method="m", scale=1, intervals=20, spacing="slope", native=False, legacy=False
):
    validate(data)
    if (
        not isfinite(scale)
        or scale <= 0
        or method not in {"m", "mc", "mr"}
        or (native and method != "m")
    ):
        raise ValueError(
            "Invalid method or scale. Native exponential requires method m."
        )
    m = Program()
    limit = data["max_frequency"]
    flight, by_type, active = {}, {}, {}
    balance = defaultdict(list)
    load = defaultdict(list)
    hubs = defaultdict(list)
    markets = defaultdict(list)
    details = []
    # Fleet conservation and candidate flight activation, Eqs. (9)–(13).
    for idx, leg in enumerate(data["legs"]):
        arc = tuple(leg["arc"])
        i, j = arc
        w = flight[arc] = m.var(f"w_{idx}", limit)
        by_type[arc] = []
        for p, cost in enumerate(leg["cost"]):
            f = m.var(f"fleet_{idx}_{p}", limit, -cost)
            by_type[arc].append(f)
            balance[i, p].append((f, 1))
            balance[j, p].append((f, -1))
            load[arc].append((f, -data["seats"][p]))
        m.equal([(w, -1)] + [(f, 1) for f in by_type[arc]])
        if leg["candidate"]:
            x = active[arc] = m.var(f"x_{idx}")
            m.row([(w, 1), (x, -limit)], high=0)
            m.row([(w, 1), (x, -1)], low=0)
    for row in balance.values():
        m.equal(row)

    for t, path in enumerate(data["paths"]):
        air = list(map(tuple, path["air"]))
        demand = round(scale * path["demand"])
        if demand <= 0:
            raise ValueError("Scaled demand rounds to zero")
        v = m.var(f"v_{t}", limit)
        alpha = m.var(f"share_{t}", 1, demand * path["revenue"], False)
        details.append((v, alpha, demand))
        # Itinerary frequency is the minimum over air legs only, Eqs. (14)–(17).
        if len(air) == 1:
            m.equal([(v, 1), (flight[air[0]], -1)])
        else:
            mu = m.var(f"min_{t}")
            for k, a in enumerate(air):
                m.row([(v, 1), (flight[a], -1)], high=0)
                m.row(
                    [(v, 1), (flight[a], -1), (mu, limit if k else -limit)],
                    low=0 if k else -limit,
                )
        if path["candidate"]:
            y = m.var(f"y_{t}")
            m.row([(v, 1), (y, -limit)], high=0)
            # Eqs. (5)–(6) require ALL candidate legs, including the two-leg case.
            required = [active[a] for a in air if a in active]
            for x in required:
                m.row([(y, 1), (x, -1)], high=0)
            if required and legacy:
                # Historical C17 kept only the last candidate leg.
                m.row([(y, 1), (required[-1], -1)], low=0)
            elif required:
                m.row([(y, 1)] + [(x, -1) for x in required], low=1 - len(required))
            else:
                m.row([(y, 1), (v, -1)], high=0)
            if len(air) == 2 and (required or not legacy):
                hubs[air[0][1]].append((y, v))
            for market in dict.fromkeys(
                [tuple(path["od"]), *(a for a in air if a in active)]
            ):
                markets[market].append(y)
        for a in air:
            load[a].append((alpha, demand))
        add_choice(m, t, v, alpha, path, data, method, intervals, spacing, native)

    # Eqs. (1)–(4), (7)–(8) and (23). Costs entered above and here give Eq. (24).
    m.service = {}
    for h, (node, users) in enumerate(hubs.items()):
        levels = [
            m.var(f"z_{h}_{k}", 1, -cost) for k, (_, cost) in enumerate(data["levels"])
        ]
        m.service[node] = levels
        opened = [(z, 1) for z in levels]
        m.row(opened, high=1)
        for y, _ in users:
            m.row(opened + [(y, -1)], low=0)
        m.row(opened + [(y, -1) for y, _ in users], high=0)
        m.row(
            [(z, q) for z, (q, _) in zip(levels, data["levels"])]
            + [(v, -1) for _, v in users],
            low=0,
        )
    for k, users in enumerate(markets.values()):
        served = m.var(f"market_{k}")
        for y in users:
            m.row([(served, 1), (y, -1)], low=0)
        m.row([(served, 1)] + [(y, -1) for y in users], high=0)
    for row in load.values():
        m.row(row, high=0)
    m.fleet = by_type
    m.details = details
    return m
