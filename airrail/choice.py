"""Piecewise constraints from MC.py and MR_0315.py."""

import gurobipy as gp
import numpy as np
from gurobipy import GRB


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


def add_mc(
    M1,
    od_AirPath_dic,
    od_AirPath_link_dic,
    flow_od_k_GRB,
    u_od_k_C31_GRB,
    u_ground_od,
    u_airline_od,
):
    """MC uses the server grid with tangent intersections for log share."""
    discrete_b_points_dict = {}
    discrete_a_points_dict = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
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
    g_od_k_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            g_od_k_GRB[o, d, k] = M1.addVar(
                lb=-GRB.INFINITY,
                ub=0,
                vtype=GRB.CONTINUOUS,
                name=f"g_od_k_{o},{d},{k}",
            )
    M1.update()
    lambda_od_k_i_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(new_b_points)):
                lambda_od_k_i_GRB[o, d, k, i] = M1.addVar(
                    lb=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"lambda_od_k_i_{o},{d},{k},{i}",
                )
    M1.update()
    z_od_k_i_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(new_b_points) - 1):
                z_od_k_i_GRB[o, d, k, i] = M1.addVar(
                    vtype=GRB.BINARY,
                    name=f"z_od_k_i_{o},{d},{k},{i}",
                )
    M1.update()
    for o, d in od_AirPath_link_dic.keys():
        for k in od_AirPath_link_dic[o, d].keys():
            new_b_points = discrete_b_points_dict[o, d, k]["b_points"]
            new_F2_b = discrete_b_points_dict[o, d, k]["F2_b"]
            M1.addConstr(
                g_od_k_GRB[o, d, k]
                >= gp.quicksum(
                    (
                        lambda_od_k_i_GRB[o, d, k, i] * new_F2_b[i]
                        for i in range(len(new_b_points))
                    )
                ),
                name=f"C_g_od_k_{o},{d},{k}",
            )
            M1.addConstr(
                flow_od_k_GRB[o, d, k]
                == gp.quicksum(
                    (
                        lambda_od_k_i_GRB[o, d, k, i] * new_b_points[i]
                        for i in range(len(new_b_points))
                    )
                ),
                name=f"C_flow_od_k_{o},{d},{k}",
            )
            M1.addConstr(
                lambda_od_k_i_GRB[o, d, k, 0] <= z_od_k_i_GRB[o, d, k, 0],
                name=f"lambda_od_k_0_{o},{d},{k}",
            )
            M1.addConstr(
                lambda_od_k_i_GRB[o, d, k, len(new_b_points) - 1]
                <= z_od_k_i_GRB[o, d, k, len(new_b_points) - 2],
                name=f"lambda_od_k_m_{o},{d},{k}",
            )
            for i in range(1, len(new_b_points) - 1):
                M1.addConstr(
                    lambda_od_k_i_GRB[o, d, k, i]
                    <= z_od_k_i_GRB[o, d, k, i - 1] + z_od_k_i_GRB[o, d, k, i],
                    name=f"lambda_od_k_1_m-1_{o},{d},{k},{i}",
                )
            M1.addConstr(
                gp.quicksum(
                    (z_od_k_i_GRB[o, d, k, i] for i in range(len(new_b_points) - 1))
                )
                == 1,
                name=f"z_sum_{o},{d},{k}",
            )
            M1.addConstr(
                gp.quicksum(
                    (lambda_od_k_i_GRB[o, d, k, i] for i in range(len(new_b_points)))
                )
                == 1,
                name=f"lambda_sum_{o},{d},{k}",
            )
    M1.update()
    h_od_k_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(1, len(a_points)):
                h_od_k_GRB[o, d, k, i] = M1.addVar(
                    lb=-GRB.INFINITY,
                    vtype=GRB.CONTINUOUS,
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    M1.update()
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            F1_a = discrete_a_points_dict[o, d, k]["F1_a"]
            for i in range(1, len(a_points)):
                M1.addConstr(
                    h_od_k_GRB[o, d, k, i]
                    <= (F1_a[i] - F1_a[i - 1])
                    / (a_points[i] - a_points[i - 1])
                    * (flow_od_k_GRB[o, d, k] - a_points[i])
                    + F1_a[i],
                    name=f"C_h_od_k_{o},{d},{k},{i}",
                )
    for o, d in od_AirPath_link_dic.keys():
        for k in od_AirPath_link_dic[o, d].keys():
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(1, len(a_points)):
                M1.addConstr(
                    g_od_k_GRB[o, d, k] - h_od_k_GRB[o, d, k, i]
                    <= u_od_k_C31_GRB[o, d, k]
                    - np.log(np.exp(u_ground_od[o, d]) + np.exp(u_airline_od[o, d])),
                    name=f"PieceWise_{o},{d},{k},{i}",
                )


def add_mr(
    M1,
    od_AirPath_dic,
    od_AirPath_link_dic,
    flow_od_k_GRB,
    u_od_k_C31_GRB,
    u_ground_od,
    u_airline_od,
):
    """MR uses its own grid and supporting lines for log remaining share."""
    discrete_b_points_dict = {}
    discrete_a_points_dict = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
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
    g_od_k_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            g_od_k_GRB[o, d, k] = M1.addVar(
                lb=-GRB.INFINITY,
                ub=0,
                vtype=GRB.CONTINUOUS,
                name=f"g_od_k_{o},{d},{k}",
            )
    M1.update()
    lambda_od_k_i_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(b_points)):
                lambda_od_k_i_GRB[o, d, k, i] = M1.addVar(
                    lb=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"lambda_od_k_i_{o},{d},{k},{i}",
                )
    M1.update()
    z_od_k_i_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            for i in range(len(b_points) - 1):
                z_od_k_i_GRB[o, d, k, i] = M1.addVar(
                    vtype=GRB.BINARY,
                    name=f"z_od_k_i_{o},{d},{k},{i}",
                )
    M1.update()
    for o, d in od_AirPath_link_dic.keys():
        for k in od_AirPath_link_dic[o, d].keys():
            b_points = discrete_b_points_dict[o, d, k]["b_points"]
            F2_b = discrete_b_points_dict[o, d, k]["F2_b"]
            M1.addConstr(
                g_od_k_GRB[o, d, k]
                >= gp.quicksum(
                    (
                        lambda_od_k_i_GRB[o, d, k, i] * F2_b[i]
                        for i in range(len(b_points))
                    )
                ),
                name=f"C_g_od_k_{o},{d},{k}",
            )
            M1.addConstr(
                flow_od_k_GRB[o, d, k]
                <= gp.quicksum(
                    (
                        lambda_od_k_i_GRB[o, d, k, i] * b_points[i]
                        for i in range(len(b_points))
                    )
                ),
                name=f"C_flow_od_k_{o},{d},{k}",
            )
            M1.addConstr(
                lambda_od_k_i_GRB[o, d, k, 0] <= z_od_k_i_GRB[o, d, k, 0],
                name=f"lambda_od_k_0_{o},{d},{k}",
            )
            M1.addConstr(
                lambda_od_k_i_GRB[o, d, k, len(b_points) - 1]
                <= z_od_k_i_GRB[o, d, k, len(b_points) - 2],
                name=f"lambda_od_k_m_{o},{d},{k}",
            )
            for i in range(1, len(b_points) - 1):
                M1.addConstr(
                    lambda_od_k_i_GRB[o, d, k, i]
                    <= z_od_k_i_GRB[o, d, k, i - 1] + z_od_k_i_GRB[o, d, k, i],
                    name=f"lambda_od_k_1_m-1_{o},{d},{k},{i}",
                )
            M1.addConstr(
                gp.quicksum(
                    (z_od_k_i_GRB[o, d, k, i] for i in range(len(b_points) - 1))
                )
                == 1,
                name=f"z_sum_{o},{d},{k}",
            )
            M1.addConstr(
                gp.quicksum(
                    (lambda_od_k_i_GRB[o, d, k, i] for i in range(len(b_points)))
                )
                == 1,
                name=f"lambda_sum_{o},{d},{k}",
            )
    M1.update()
    h_od_k_GRB = {}
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(len(a_points)):
                h_od_k_GRB[o, d, k, i] = M1.addVar(
                    lb=-GRB.INFINITY,
                    ub=0,
                    vtype=GRB.CONTINUOUS,
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    M1.update()
    for o, d in od_AirPath_dic.keys():
        for k in od_AirPath_dic[o, d]:
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            F1_a = discrete_a_points_dict[o, d, k]["F1_a"]
            F1_a_deri = discrete_a_points_dict[o, d, k]["F1_a_deri"]
            for i in range(len(a_points)):
                M1.addConstr(
                    h_od_k_GRB[o, d, k, i]
                    <= F1_a_deri[i] * (flow_od_k_GRB[o, d, k] - a_points[i]) + F1_a[i],
                    name=f"h_od_k_{o},{d},{k},{i}",
                )
    for o, d in od_AirPath_link_dic.keys():
        for k in od_AirPath_link_dic[o, d].keys():
            a_points = discrete_a_points_dict[o, d, k]["a_points"]
            for i in range(len(a_points)):
                M1.addConstr(
                    g_od_k_GRB[o, d, k] - h_od_k_GRB[o, d, k, i]
                    <= u_od_k_C31_GRB[o, d, k]
                    - np.log(np.exp(u_ground_od[o, d]) + np.exp(u_airline_od[o, d])),
                    name=f"PieceWise_{o},{d},{k},{i}",
                )
