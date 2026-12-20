"""M · Nonconvex multinomial logit model.

The common network and profit terms are defined in model.py.
Run the synthetic case with python -m airrail --demo --method m.
"""

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from .inputs import Network

CANDIDATE_PENALTY = 30
RAIL_MULTIPLIER = 0.35


def add_choice(
    model: gp.Model, data: Network, flow, utility, rail_utility, airline_utility
):
    """Create the exponential terms and quadratic passenger limits."""
    exp_utility = {}
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            exp_utility[o, d, k] = model.addVar(
                vtype=GRB.CONTINUOUS,
                lb=0,
                name=f"exp_u_od_k_{o},{d},{k}",
            )
    model.update()
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            model.addGenConstrExp(
                utility[o, d, k],
                exp_utility[o, d, k],
                name=f"C2_exp_u_od_k_{o}_{d}_{k}",
            )
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            model.addConstr(
                flow[o, d, k]
                * (
                    exp_utility[o, d, k]
                    + np.exp(rail_utility[o, d])
                    + np.exp(airline_utility[o, d])
                )
                <= exp_utility[o, d, k] * data.od_demand_dic[o, d],
                f"C28_od_k_({o},{d})_{k}",
            )
    model.update()
