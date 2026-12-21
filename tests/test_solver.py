"""Small tests run on GitHub. Set AIRRAIL_DATA to test the private instance locally."""

import math
import os
import unittest
from pathlib import Path
from types import SimpleNamespace

import gurobipy as gp
from gurobipy import GRB

from airrail.inputs import transfer_paths
from airrail.model import add_c17
from airrail.solve import BASELINE, outcome, run, verify_files


class NetworkTests(unittest.TestCase):
    def test_solver_version(self):
        requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
        version = ".".join(map(str, gp.gurobi.version()))
        self.assertIn(
            f"gurobipy=={version}", requirements.read_text("utf-8").splitlines()
        )

    def test_c17_uses_final_candidate_leg(self):
        with gp.Env(empty=True) as env:
            env.setParam("OutputFlag", 0)
            env.start()
            with gp.Model(env=env) as model:
                legs = [(1, 2), (2, 3)]
                x = model.addVars(legs, vtype=GRB.BINARY)
                y = model.addVars([(1, 3, 1)], vtype=GRB.BINARY)
                add_c17(model, {(1, 3): {1: legs}}, x, y)
                model.update()
                self.assertEqual(model.NumConstrs, 1)
                row = model.getConstrs()[0]
                self.assertEqual(row.Sense, GRB.GREATER_EQUAL)
                self.assertEqual(row.RHS, 0)
                self.assertEqual(model.getCoeff(row, x[1, 2]), 0)
                self.assertEqual(model.getCoeff(row, x[2, 3]), -1)
                self.assertEqual(model.getCoeff(row, y[1, 3, 1]), 1)

    def test_transfer_scope(self):
        routes = {(1, 3): {1: [(1, 2), (2, 3)]}, (4, 3): {1: [(4, 2), (2, 3)]}}
        hubs = transfer_paths({2}, {(1, 2)}, routes, {(1, 2), (2, 3), (4, 2)})
        self.assertEqual(hubs, {2: {(1, 3): {1}}})

    def test_time_limit(self):
        m = SimpleNamespace(Status=GRB.TIME_LIMIT, Runtime=2, SolCount=0, ObjBound=200)
        self.assertIsNone(outcome(m)["incumbent"])
        m.SolCount, m.ObjVal, m.MIPGap = 1, 160, 0.25
        result = outcome(m)
        self.assertEqual(result["status"], "time_limit")
        self.assertEqual(result["incumbent"], 160)
        self.assertEqual(result["upper_bound"], 200)

    def test_round_trip(self):
        # One flight each way. Compute the outside-option share directly.
        cap = math.exp(-1 + 0.015) / (
            math.exp(-1 + 0.015) + math.exp(-0.35) + math.exp(-0.90)
        )
        result = run("m")
        self.assertEqual(result["status"], "optimal")
        self.assertEqual(result["source"], "model_m.py")
        self.assertAlmostEqual(
            result["incumbent"], 2 * (120 * 100 * cap - 500), delta=0.05
        )
        self.assertEqual(result["counts"]["NumGenConstrs"], 2)
        self.assertEqual(result["counts"]["NumQConstrs"], 2)

    def test_discrete_models(self):
        for method in ("mc", "mr"):
            with self.subTest(method=method):
                result = run(method)
                self.assertEqual(result["source"], f"model_{method}.py")
                self.assertEqual(result["status"], "optimal")
                self.assertGreater(result["incumbent"], 0)
                self.assertEqual(result["counts"]["NumQConstrs"], 0)


@unittest.skipUnless(os.environ.get("AIRRAIL_DATA"), "Private CD inputs required")
class ReferenceTests(unittest.TestCase):
    def test_full_formulations(self):
        for method in BASELINE["models"]:
            with self.subTest(method=method):
                report = run(
                    method, Path(os.environ["AIRRAIL_DATA"]), check=True, verify_lp=True
                )
                self.assertTrue(report["matches_reference"])

    @unittest.skipUnless(os.environ.get("AIRRAIL_SOURCE"), "Original scripts required")
    def test_reference_file_digests(self):
        verify_files(
            Path(os.environ["AIRRAIL_SOURCE"]),
            {
                entry["reference_file"]: entry["reference_sha256"]
                for entry in BASELINE["models"].values()
            },
        )
