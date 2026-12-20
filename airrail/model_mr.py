"""MR · Relaxed piecewise linear model.

The common network and profit terms are defined in model.py.
Run the synthetic case with python -m airrail --demo --method mr.
"""

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from .inputs import Network

CANDIDATE_PENALTY = 10
RAIL_MULTIPLIER = 0.35


def add_choice(
    model: gp.Model, data: Network, flow, utility, rail_utility, airline_utility
):
    """Use secants for log share and outer approximation by tangents for log remaining share."""
    discrete_b_points_dict = {}
    discrete_a_points_dict = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            b_points_left = np.linspace(1e-14, 0.5, 51)
            F2_b_left = [np.log(b) for b in b_points_left]
            a_points_left = np.linspace(1e-14, 0.5, 51)
            F1_a_left = [np.log(1 - a) for a in a_points_left]
            b_points_right = 1 - a_points_left[:-1][::-1]
            F2_b_right = F1_a_left[:-1][::-1]
            b_points = np.concatenate((b_points_left, b_points_right))
            F2_b = np.concatenate((F2_b_left, F2_b_right))
            discrete_b_points_dict[o, d, k] = {"b_points": b_points, "F2_b": F2_b}
            a_points_right = 1 - b_points_left[:-1][::-1]
            F1_a_right = F2_b_left[:-1][::-1]
            a_points = np.concatenate([a_points_left, a_points_right])
            F1_a = np.concatenate([F1_a_left, F1_a_right])
            F1_a_deri = [-1 / (1 - a) for a in a_points]
            discrete_a_points_dict[o, d, k] = {
                "a_points": a_points,
                "F1_a": F1_a,
                "F1_a_deri": F1_a_deri,
            }

    # Interpolate log(alpha) using one active interval per itinerary.
    log_share = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            log_share[o, d, k] = model.addVar(
                lb=-GRB.INFINITY,
                ub=0,
                vtype=GRB.CONTINUOUS,
                name=f"g_od_k_{o},{d},{k}",
            )
    model.update()
    weight = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(b_points)):
                weight[o, d, k, i] = model.addVar(
                    lb=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"lambda_od_k_i_{o},{d},{k},{i}",
                )
    model.update()
    segment = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(b_points) - 1):
                segment[o, d, k, i] = model.addVar(
                    vtype=GRB.BINARY,
                    name=f"z_od_k_i_{o},{d},{k},{i}",
                )
    model.update()
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            F2_b = discrete_b_points_dict[o, d, k]["F2_b"]
            model.addConstr(
                log_share[o, d, k]
                >= gp.quicksum(
                    (weight[o, d, k, i] * F2_b[i] for i in range(len(b_points)))
                ),
                name=f"C_g_od_k_{o},{d},{k}",
            )
            model.addConstr(
                flow[o, d, k]
                <= gp.quicksum(
                    (weight[o, d, k, i] * b_points[i] for i in range(len(b_points)))
                ),
                name=f"C_flow_od_k_{o},{d},{k}",
            )
            model.addConstr(
                weight[o, d, k, 0] <= segment[o, d, k, 0],
                name=f"lambda_od_k_0_{o},{d},{k}",
            )
            model.addConstr(
                weight[o, d, k, len(b_points) - 1]
                <= segment[o, d, k, len(b_points) - 2],
                name=f"lambda_od_k_m_{o},{d},{k}",
            )
            for i in range(1, len(b_points) - 1):
                model.addConstr(
                    weight[o, d, k, i] <= segment[o, d, k, i - 1] + segment[o, d, k, i],
                    name=f"lambda_od_k_1_m-1_{o},{d},{k},{i}",
                )
            model.addConstr(
                gp.quicksum((segment[o, d, k, i] for i in range(len(b_points) - 1)))
                == 1,
                name=f"z_sum_{o},{d},{k}",
            )
            model.addConstr(
                gp.quicksum((weight[o, d, k, i] for i in range(len(b_points)))) == 1,
                name=f"lambda_sum_{o},{d},{k}",
            )
    model.update()

    # Tangents give an outer approximation of log(1 - alpha).
    log_remaining = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(len(a_points)):
                log_remaining[o, d, k, i] = model.addVar(
                    lb=-GRB.INFINITY,
                    ub=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    model.update()
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            F1_a = discrete_a_points_dict[o, d, k]["F1_a"]
            F1_a_deri = discrete_a_points_dict[o, d, k]["F1_a_deri"]
            for i in range(len(a_points)):
                model.addConstr(
                    log_remaining[o, d, k, i]
                    <= F1_a_deri[i] * (flow[o, d, k] - a_points[i]) + F1_a[i],
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(len(a_points)):
                model.addConstr(
                    log_share[o, d, k] - log_remaining[o, d, k, i]
                    <= utility[o, d, k]
                    - np.log(
                        np.exp(rail_utility[o, d]) + np.exp(airline_utility[o, d])
                    ),
                    name=f"PieceWise_{o},{d},{k},{i}",
                )
