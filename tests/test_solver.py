"""Run with python -m unittest discover -s tests."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from airrail.choice import share_cap
from airrail.model import build
from airrail.solve import solve

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "demo.json"


class Tests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text())

    def test_envelopes(self):
        u = np.linspace(-25, 25, 5001)
        exact = share_cap(u)
        for grid in ("uniform", "slope"):
            for n in (2, 10, 20, 50, 100):
                conservative = share_cap(u, "mc", n, grid)
                relaxed = share_cap(u, "mr", n, grid)
                self.assertTrue(np.all(conservative <= exact + 1e-10))
                self.assertTrue(np.all(relaxed >= exact - 1e-10))

    def test_profit_and_bounds(self):
        results = [solve(self.data, m, gap=0) for m in ("mc", "m", "mr")]
        self.assertTrue(all(r["status"] == "optimal" for r in results))
        lower, m, upper = [r["solution"]["profit"] for r in results]
        self.assertLessEqual(lower, m)
        self.assertLessEqual(m, upper)
        self.assertAlmostEqual(m, 189639.247834, places=4)
        sol = results[1]["solution"]
        self.assertEqual(sol["services"], {"B": 2})
        self.assertAlmostEqual(
            sol["profit"], sol["revenue"] - sol["flight_cost"] - sol["transfer_cost"]
        )
        for flight in sol["flights"]:
            self.assertLessEqual(
                flight["passengers"],
                np.dot(flight["by_type"], self.data["seats"]) + 1e-6,
            )

    def test_two_candidate_legs(self):
        # Only B-C can profitably operate. A-B must not be forced on by B-C.
        for leg in self.data["legs"][:2]:
            leg.update(candidate=True, cost=[1e7, 2e7])
        sol = solve(self.data)["solution"]
        self.assertEqual(sol["paths"][4]["frequency"], 0)
        self.assertGreater(sol["paths"][2]["frequency"], 0)
        self.assertEqual(sol["services"], {})
        legacy = solve(self.data, legacy=True)["solution"]
        self.assertLess(legacy["profit"], sol["profit"])

    def test_no_service(self):
        for leg in self.data["legs"]:
            leg.update(cost=[1e8, 2e8])
        for method in ("mc", "m", "mr"):
            sol = solve(self.data, method)["solution"]
            self.assertAlmostEqual(sol["profit"], 0)
            self.assertTrue(all(p["passengers"] == 0 for p in sol["paths"]))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            build(self.data, scale=0)
        self.data["paths"][0]["air"] = [["A", "Z"]]
        with self.assertRaises(ValueError):
            build(self.data)

    def test_no_incumbent(self):
        with patch(
            "airrail.solve.highs", return_value=("limit", None, None, "stopped")
        ):
            result = solve(self.data)
            self.assertIsNone(result["solution"])
            self.assertIsNone(result["relative_gap"])

    @unittest.skipUnless(
        os.getenv("TEST_GUROBI") == "1", "Set TEST_GUROBI=1 with a valid license"
    )
    def test_gurobi(self):
        for backend, method in [
            ("native", "m"),
            ("gurobi", "m"),
            ("gurobi", "mc"),
            ("gurobi", "mr"),
        ]:
            a = solve(self.data, method, backend, gap=0)
            b = solve(self.data, method, gap=0)
            self.assertEqual(a["status"], "optimal")
            self.assertAlmostEqual(
                a["solution"]["profit"], b["solution"]["profit"], delta=0.02
            )
