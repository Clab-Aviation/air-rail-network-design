"""MC · Conservative piecewise linear model.

The common network and profit terms are defined in model.py.
Run the synthetic case with python -m airrail --demo --method mc.
"""

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from .inputs import Network

CANDIDATE_PENALTY = 40
RAIL_MULTIPLIER = 0.45


def batch_calculate_intersections(a_points, func_type):
    a1 = a_points[:-1]
    a2 = a_points[1:]
    if func_type == "ln(1-alpha)":
        k1 = -1 / (1 - a1)
        k2 = -1 / (1 - a2)
        b1 = np.log(1 - a1) - k1 * a1
        b2 = np.log(1 - a2) - k2 * a2
    else:
        k1 = 1 / a1
        k2 = 1 / a2
        b1 = np.log(a1) - k1 * a1
        b2 = np.log(a2) - k2 * a2
    with np.errstate(divide="ignore", invalid="ignore"):
        x_inters = (b2 - b1) / (k1 - k2)
        y_inters = k1 * x_inters + b1
    return (x_inters, y_inters)


def add_choice(
    model: gp.Model, data: Network, flow, utility, rail_utility, airline_utility
):
    """Use tangent intersections for log share and secants for log remaining share."""
    discrete_b_points_dict = {}
    discrete_a_points_dict = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            b_points_left = np.linspace(1e-38, 0.5, 51)
            F2_b_left = [np.log(b) for b in b_points_left]
            x_inters_left, y_inters_left = batch_calculate_intersections(
                b_points_left, "ln(alpha)"
            )
            new_b_points_left = np.repeat(b_points_left, 2)[1:-1]
            new_b_points_left[1::2] = x_inters_left
            new_F2_b_left = np.repeat(F2_b_left, 2)[1:-1]
            new_F2_b_left[1::2] = y_inters_left
            a_points_left = np.linspace(1e-38, 0.5, 51)
            F1_a_left = [np.log(1 - a) for a in a_points_left]
            x_inters_right, y_inters_right = batch_calculate_intersections(
                a_points_left, "ln(1-alpha)"
            )
            new_b_points_right = 1 - np.repeat(a_points_left, 2)[1:][::-1]
            new_b_points_right[1::2] = 1 - x_inters_right[::-1]
            new_F2_b_right = np.repeat(F1_a_left, 2)[1:][::-1]
            new_F2_b_right[1::2] = y_inters_right[::-1]
            b_points = np.concatenate((new_b_points_left, new_b_points_right))
            F2_b = np.concatenate((new_F2_b_left, new_F2_b_right))
            discrete_b_points_dict[o, d, k] = {"b_points": b_points, "F2_b": F2_b}
            a_points_right = 1 - b_points_left[:-1][::-1]
            F1_a_left = [np.log(1 - a) for a in a_points_left]
            F1_a_right = F2_b_left[:-1][::-1]
            a_points = np.concatenate((a_points_left, a_points_right))
            F1_a = np.concatenate((F1_a_left, F1_a_right))
            discrete_a_points_dict[o, d, k] = {"a_points": a_points, "F1_a": F1_a}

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
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(new_b_points)):
                weight[o, d, k, i] = model.addVar(
                    lb=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"lambda_od_k_i_{o},{d},{k},{i}",
                )
    model.update()
    segment = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(new_b_points) - 1):
                segment[o, d, k, i] = model.addVar(
                    vtype=GRB.BINARY,
                    name=f"z_od_k_i_{o},{d},{k},{i}",
                )
    model.update()
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            new_F2_b = discrete_b_points_dict[o, d, k]["F2_b"]
            model.addConstr(
                log_share[o, d, k]
                >= gp.quicksum(
                    (weight[o, d, k, i] * new_F2_b[i] for i in range(len(new_b_points)))
                ),
                name=f"C_g_od_k_{o},{d},{k}",
            )
            model.addConstr(
                flow[o, d, k]
                == gp.quicksum(
                    (
                        weight[o, d, k, i] * new_b_points[i]
                        for i in range(len(new_b_points))
                    )
                ),
                name=f"C_flow_od_k_{o},{d},{k}",
            )
            model.addConstr(
                weight[o, d, k, 0] <= segment[o, d, k, 0],
                name=f"lambda_od_k_0_{o},{d},{k}",
            )
            model.addConstr(
                weight[o, d, k, len(new_b_points) - 1]
                <= segment[o, d, k, len(new_b_points) - 2],
                name=f"lambda_od_k_m_{o},{d},{k}",
            )
            for i in range(1, len(new_b_points) - 1):
                model.addConstr(
                    weight[o, d, k, i] <= segment[o, d, k, i - 1] + segment[o, d, k, i],
                    name=f"lambda_od_k_1_m-1_{o},{d},{k},{i}",
                )
            model.addConstr(
                gp.quicksum((segment[o, d, k, i] for i in range(len(new_b_points) - 1)))
                == 1,
                name=f"z_sum_{o},{d},{k}",
            )
            model.addConstr(
                gp.quicksum((weight[o, d, k, i] for i in range(len(new_b_points))))
                == 1,
                name=f"lambda_sum_{o},{d},{k}",
            )
    model.update()

    # Secants underestimate log(1 - alpha).
    log_remaining = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(1, len(a_points)):
                log_remaining[o, d, k, i] = model.addVar(
                    lb=-GRB.INFINITY,
                    vtype=GRB.CONTINUOUS,
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    model.update()
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            F1_a = discrete_a_points_dict[o, d, k]["F1_a"]
            for i in range(1, len(a_points)):
                model.addConstr(
                    log_remaining[o, d, k, i]
                    <= (F1_a[i] - F1_a[i - 1])
                    / (a_points[i] - a_points[i - 1])
                    * (flow[o, d, k] - a_points[i])
                    + F1_a[i],
                    name=f"C_h_od_k_{o},{d},{k},{i}",
                )
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(1, len(a_points)):
                model.addConstr(
                    log_share[o, d, k] - log_remaining[o, d, k, i]
                    <= utility[o, d, k]
                    - np.log(
                        np.exp(rail_utility[o, d]) + np.exp(airline_utility[o, d])
                    ),
                    name=f"PieceWise_{o},{d},{k},{i}",
                )
