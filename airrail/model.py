"""Gurobi network design with the original row names and construction order."""

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from .choice import add_mc, add_mr
from .inputs import Network


def add_c17(M1, od_AirCanPath_CanAirlink_dic, x_a_C35_GRB, y_od_k_C36_GRB):
    """Preserve the source lower bound on the last candidate leg."""
    for o, d in od_AirCanPath_CanAirlink_dic.keys():
        for k in od_AirCanPath_CanAirlink_dic[o, d].keys():
            for i, j in od_AirCanPath_CanAirlink_dic[o, d][k]:
                C17_rhs = gp.LinExpr(0.0)
                C17_rhs.addTerms(1, x_a_C35_GRB[i, j])
            M1.addConstr(
                y_od_k_C36_GRB[o, d, k] >= C17_rhs,
                f"C17_od_k_({o},{d},{k})",
            )


def add_choice(
    M1,
    data: Network,
    method,
    flow_od_k_GRB,
    u_od_k_C31_GRB,
    v_od_k_C32_GRB,
    y_od_k_C36_GRB,
):
    """C26–C28. Utility, outside options and passenger choice."""
    candidate_u_od_k = {}
    for od_pair in data.od_AirCanPath_dic:
        if od_pair in data.u_od_k_dic:
            path_nums = data.od_AirCanPath_dic[od_pair]
            selected_values = {}
            for path_num in path_nums:
                if path_num in data.u_od_k_dic[od_pair]:
                    selected_values[path_num] = data.u_od_k_dic[od_pair][path_num]
            if selected_values:
                candidate_u_od_k[od_pair] = selected_values
    beta_k_v_od = 0.015
    M_C26 = {"m": 30, "mc": 40, "mr": 10}[method]
    C26_RHS_dic = {}
    for o, d in data.od_AirCanPath_dic.keys():
        for k in data.od_AirCanPath_dic[o, d]:
            C26_RHS_dic[o, d, k] = gp.LinExpr(0.0)
            C26_RHS_dic[o, d, k].addConstant(candidate_u_od_k[o, d][k])
            C26_RHS_dic[o, d, k].addConstant(-M_C26)
            C26_RHS_dic[o, d, k].addTerms(M_C26, y_od_k_C36_GRB[o, d, k])
            C26_RHS_dic[o, d, k].addTerms(beta_k_v_od, v_od_k_C32_GRB[o, d, k])
    if method == "m":
        for o, d in data.od_AirCanPath_dic.keys():
            for k in data.od_AirCanPath_dic[o, d]:
                M1.addConstr(
                    u_od_k_C31_GRB[o, d, k] == C26_RHS_dic[o, d, k],
                    f"C26_od_k_({o},{d},{k})",
                )
    else:
        for o, d in data.od_AirCanPath_dic.keys():
            for k in data.od_AirCanPath_dic[o, d]:
                M1.addConstr(
                    u_od_k_C31_GRB[o, d, k] == C26_RHS_dic[o, d, k],
                    f"C25_od_k_({o},{d},{k})",
                )
    M1.update()
    existing_u_od_k = {}
    for od_pair in data.od_AirExitPath_dic:
        if od_pair in data.u_od_k_dic:
            path_num = next(iter(data.od_AirExitPath_dic[od_pair]))
            if path_num in data.u_od_k_dic[od_pair]:
                existing_u_od_k[od_pair] = {
                    path_num: data.u_od_k_dic[od_pair][path_num]
                }
    C27_RHS_dic = {}
    for o, d in data.od_AirExitPath_dic.keys():
        for k in data.od_AirExitPath_dic[o, d]:
            C27_RHS_dic[o, d, k] = gp.LinExpr(0)
            C27_RHS_dic[o, d, k].addConstant(existing_u_od_k[o, d][k])
            C27_RHS_dic[o, d, k].addTerms(beta_k_v_od, v_od_k_C32_GRB[o, d, k])
            M1.addConstr(
                u_od_k_C31_GRB[o, d, k] == C27_RHS_dic[o, d, k],
                f"C27_od_k_({o},{d},{k})",
            )
    if method == "m":
        exp_u_od_k_GRB = {}
        for o, d in data.od_AirPath_link_dic.keys():
            for k in data.od_AirPath_link_dic[o, d].keys():
                exp_u_od_k_GRB[o, d, k] = M1.addVar(
                    vtype=GRB.CONTINUOUS,
                    lb=0,
                    name=f"exp_u_od_k_{o},{d},{k}",
                )
        M1.update()
        for o, d in data.od_AirPath_link_dic.keys():
            for k in data.od_AirPath_link_dic[o, d].keys():
                M1.addGenConstrExp(
                    u_od_k_C31_GRB[o, d, k],
                    exp_u_od_k_GRB[o, d, k],
                    name=f"C2_exp_u_od_k_{o}_{d}_{k}",
                )
    u_od = {**candidate_u_od_k, **existing_u_od_k}
    u_ground_od = {}
    for o, d in u_od:
        utility_multiplier = 0.45 if method == "mc" else 0.35
        values = list(u_od[o, d].values())
        if values:
            u_ground_od[o, d] = values[0] * utility_multiplier
    u_airline_od = {}
    for o, d in u_od:
        utility_multiplier = 0.90
        values = list(u_od[o, d].values())
        if values:
            u_airline_od[o, d] = values[0] * utility_multiplier
    if method == "m":
        for o, d in data.od_AirPath_link_dic.keys():
            for k in data.od_AirPath_link_dic[o, d].keys():
                M1.addConstr(
                    flow_od_k_GRB[o, d, k]
                    * (
                        exp_u_od_k_GRB[o, d, k]
                        + np.exp(u_ground_od[o, d])
                        + np.exp(u_airline_od[o, d])
                    )
                    <= exp_u_od_k_GRB[o, d, k] * data.od_demand_dic[o, d],
                    f"C28_od_k_({o},{d})_{k}",
                )
        M1.update()
    elif method == "mc":
        add_mc(
            M1,
            data.od_AirPath_dic,
            data.od_AirPath_link_dic,
            flow_od_k_GRB,
            u_od_k_C31_GRB,
            u_ground_od,
            u_airline_od,
        )
    else:
        add_mr(
            M1,
            data.od_AirPath_dic,
            data.od_AirPath_link_dic,
            flow_od_k_GRB,
            u_od_k_C31_GRB,
            u_ground_od,
            u_airline_od,
        )


def set_profit(M1, data: Network, method, flow_od_k_GRB, z_i_h_C37_GRB, w_a_p_C34_GRB):
    """Maximize airline receipts less weekly investment and operating costs."""
    obj_C9_Term1 = gp.LinExpr(0.0)
    if method == "m":
        for o, d in data.od_AirPath_price_dic.keys():
            for k in data.od_AirPath_price_dic[o, d].keys():
                obj_C9_Term1.addTerms(
                    data.od_AirPath_price_dic[o, d][k], flow_od_k_GRB[o, d, k]
                )
    else:
        for o, d in data.od_AirPath_price_dic.keys():
            for k in data.od_AirPath_price_dic[o, d].keys():
                obj_C9_Term1.addTerms(
                    data.od_AirPath_price_dic[o, d][k] * data.od_demand_dic[o, d],
                    flow_od_k_GRB[o, d, k],
                )
    obj_C9_Term2 = gp.LinExpr(0.0)
    for i in data.CanNode_investCost.keys():
        for h in data.CanNode_investCost[i].keys():
            obj_C9_Term2.addTerms(
                data.CanNode_investCost[i][h] * 7, z_i_h_C37_GRB[i, h]
            )
    obj_C9_Term4 = gp.LinExpr(0.0)
    for i, j in data.CanLink_cost.keys():
        for p in data.CanLink_cost[i, j].keys():
            obj_C9_Term4.addTerms(data.CanLink_cost[i, j][p], w_a_p_C34_GRB[i, j, p])
    obj_C9_Term5 = gp.LinExpr(0.0)
    for i, j in data.ExistLink_cost.keys():
        for p in data.ExistLink_cost[i, j].keys():
            obj_C9_Term5.addTerms(data.ExistLink_cost[i, j][p], w_a_p_C34_GRB[i, j, p])
    obj_C9_GRB = obj_C9_Term1 - obj_C9_Term2 - obj_C9_Term4 - obj_C9_Term5
    M1.update()
    M1.setObjective(obj_C9_GRB, GRB.MAXIMIZE)


def populate(M1: gp.Model, data: Network, method: str):
    """Build the complete formulation in an empty Gurobi model."""

    # Decision variables in server order, including all 220 frequency selectors.
    flow_od_k_GRB = {}
    for o, d in data.od_AirPath_dic.keys():
        for k in data.od_AirPath_dic[o, d]:
            flow_od_k_GRB[o, d, k] = M1.addVar(
                lb=0,
                vtype=GRB.CONTINUOUS,
                name=f"flow_od_k_{o},{d},{k}",
            )
    M1.update()
    z_i_h_C37_GRB = {}
    for i in data.CanNode_set:
        for h in data.NodeServiceLevel_set:
            z_i_h_C37_GRB[i, h] = M1.addVar(vtype=GRB.BINARY, name=f"z_ih_C37_{i}_{h}")
    M1.update()
    y_od_k_C36_GRB = {}
    for o, d in data.od_AirCanPath_dic.keys():
        for k in data.od_AirCanPath_dic[o, d]:
            y_od_k_C36_GRB[o, d, k] = M1.addVar(
                vtype=GRB.BINARY, name=f"y_od_k_{o}_{d}_{k}"
            )
    M1.update()
    x_a_C35_GRB = {}
    for i, j in data.CanFlightLeg_set:
        x_a_C35_GRB[i, j] = M1.addVar(vtype=GRB.BINARY, name=f"x_a_{i}_{j}")
    M1.update()
    w_a_C33_GRB = {}
    for i, j in data.AirLink_od_AirPath_dic.keys():
        w_a_C33_GRB[i, j] = M1.addVar(lb=0.0, vtype=GRB.INTEGER, name=f"w_a_{i}_{j}")
    M1.update()
    w_a_p_C34_GRB = {}
    for i, j in data.AirLink_od_AirPath_dic.keys():
        for p in data.P:
            w_a_p_C34_GRB[i, j, p] = M1.addVar(
                lb=0,
                vtype=GRB.INTEGER,
                name=f"w_a_p_{i},{j},{p}",
            )
    M1.update()
    v_od_k_C32_GRB = {}
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            v_od_k_C32_GRB[o, d, k] = M1.addVar(
                lb=0,
                vtype=GRB.INTEGER,
                name=f"v_od_k_{o}_{d}_{k}",
            )
    M1.update()
    u_od_k_C31_GRB = {}
    for o, d in data.od_AirPath_link_dic.keys():
        for k in data.od_AirPath_link_dic[o, d].keys():
            u_od_k_C31_GRB[o, d, k] = M1.addVar(
                lb=-GRB.INFINITY,
                vtype=GRB.CONTINUOUS,
                name=f"u_od_k_{o},{d},{k}",
            )
    M1.update()
    zeta_rs_C38_GRB = {}
    for r, s in data.rs_od_AirCanPath_dic.keys():
        zeta_rs_C38_GRB[r, s] = M1.addVar(vtype=GRB.BINARY, name=f"zeta_rs_{r}_{s}")
    M1.update()
    miu_a_od_k_C39_GRB = {}
    for i, j in data.AirLink_od_AirPath_dic.keys():
        for o, d in data.AirLink_od_AirPath_dic[i, j].keys():
            for k in data.AirLink_od_AirPath_dic[i, j][o, d]:
                miu_a_od_k_C39_GRB[i, j, o, d, k] = M1.addVar(
                    vtype=GRB.BINARY,
                    name=f"miu_a_k_od_{i}_{j}_{k}_{o}_{d}",
                )
    M1.update()

    # Tie candidate itinerary frequency to its selection.
    M = 70
    if method == "mc":
        for o, d in data.od_AirCanPath_CanAirlink_dic.keys():
            for k in data.od_AirCanPath_CanAirlink_dic[o, d].keys():
                M1.addConstr(
                    v_od_k_C32_GRB[o, d, k] <= M * y_od_k_C36_GRB[o, d, k],
                    f"C_od_k_({o},{d},{k})",
                )
        M1.update()
    else:
        for o, d in data.od_AirCanPath_CanAirlink_dic.keys():
            for k in data.od_AirCanPath_CanAirlink_dic[o, d].keys():
                M1.addConstr(
                    v_od_k_C32_GRB[o, d, k] <= M * y_od_k_C36_GRB[o, d, k],
                    f"C_a_k_od_({o},{d},{k})",
                )

    # C30. M uses passenger counts. MC and MR use shares.
    C30_LHS_dic = {}
    if method == "m":
        for i, j in data.AirLink_od_AirPath_dic.keys():
            C30_LHS_dic[i, j] = gp.LinExpr(0.0)
            for o, d in data.AirLink_od_AirPath_dic[i, j].keys():
                for k in data.AirLink_od_AirPath_dic[i, j][o, d]:
                    C30_LHS_dic[i, j].addTerms(1, flow_od_k_GRB[o, d, k])
    else:
        for i, j in data.AirLink_od_AirPath_dic.keys():
            C30_LHS_dic[i, j] = gp.LinExpr(0.0)
            for o, d in data.AirLink_od_AirPath_dic[i, j].keys():
                for k in data.AirLink_od_AirPath_dic[i, j][o, d]:
                    C30_LHS_dic[i, j].addTerms(
                        data.od_demand_dic[o, d], flow_od_k_GRB[o, d, k]
                    )
    C30_RHS_dic = {}
    for i, j in data.AirLink_od_AirPath_dic.keys():
        C30_RHS_dic[i, j] = gp.LinExpr(0.0)
        for p in data.P:
            C30_RHS_dic[i, j].addTerms(
                data.FlightLeg_AirCate_UnitCapa[i, j, p], w_a_p_C34_GRB[i, j, p]
            )
    for i, j in data.AirLink_od_AirPath_dic.keys():
        M1.addConstr(C30_LHS_dic[i, j] <= C30_RHS_dic[i, j], f"C30_a_{i},{j}")
    M1.update()

    # C10 and C13–C15. Transfer activation, service levels and capacity.
    C10_LHS_dic = {}
    for i in data.CanNode_set:
        C10_LHS_dic[i] = gp.LinExpr(0.0)
        for i_, h in z_i_h_C37_GRB.keys():
            if i_ == i:
                C10_LHS_dic[i].addTerms(1, z_i_h_C37_GRB[i, h])
        M1.addConstr(C10_LHS_dic[i] <= 1, f"C10_{i}")
    M1.update()
    C13_RHS_dic = {}
    for i in data.CanNode_set:
        C13_RHS_dic[i] = gp.LinExpr(0.0)
    for i, h in z_i_h_C37_GRB.keys():
        C13_RHS_dic[i].addTerms(1, z_i_h_C37_GRB[i, h])
    C13_LHS_dic = {}
    for i in data.CanNode_od_AirCanPath_dic.keys():
        for o, d in data.CanNode_od_AirCanPath_dic[i].keys():
            for k in data.CanNode_od_AirCanPath_dic[i][o, d]:
                C13_LHS_dic[i] = gp.LinExpr(0.0)
                C13_LHS_dic[i].addTerms(1, y_od_k_C36_GRB[o, d, k])
                M1.addConstr(
                    C13_LHS_dic[i] <= C13_RHS_dic[i],
                    f"C13_i_od_k_{i}_({o},{d})_{k}",
                )
    C14_LHS_dic = {}
    for node_i in data.CanNode_set:
        C14_LHS_dic[node_i] = gp.LinExpr(0.0)
        for h in data.NodeServiceLevel_set:
            C14_LHS_dic[node_i].addTerms(1, z_i_h_C37_GRB[node_i, h])
    C14_RHS_dic = {}
    for node_i in data.CanNode_od_AirCanPath_dic.keys():
        C14_RHS_dic[node_i] = gp.LinExpr(0.0)
        for o, d in data.CanNode_od_AirCanPath_dic[node_i].keys():
            for k in data.CanNode_od_AirCanPath_dic[node_i][o, d]:
                C14_RHS_dic[node_i].addTerms(1, y_od_k_C36_GRB[o, d, k])
    for node_i in data.CanNode_od_AirCanPath_dic.keys():
        M1.addConstr(C14_LHS_dic[node_i] <= C14_RHS_dic[node_i], f"C14_i_{node_i}")
    M1.update()
    C15_LHS_dic = {}
    for node_i in data.CanNode_set:
        C15_LHS_dic[node_i] = gp.LinExpr(0.0)
        for h in data.NodeServiceLevel_set:
            C15_LHS_dic[node_i].addTerms(
                data.Q_i_h_dic[node_i][h] * 7, z_i_h_C37_GRB[node_i, h]
            )
    C15_RHS_dic = {}
    for node_i in data.CanNode_od_AirCanPath_dic:
        C15_RHS_dic[node_i] = gp.LinExpr(0.0)
        for o, d in data.CanNode_od_AirCanPath_dic[node_i].keys():
            for k in data.CanNode_od_AirCanPath_dic[node_i][o, d]:
                C15_RHS_dic[node_i].addTerms(1, v_od_k_C32_GRB[o, d, k])
        M1.addConstr(
            C15_LHS_dic[node_i] >= C15_RHS_dic[node_i],
            f"C15_Capacity_p_i_({p},{node_i})",
        )
    M1.update()

    # C11–C12. Market selection.
    for r, s in data.rs_od_AirCanPath_dic.keys():
        for o, d in data.rs_od_AirCanPath_dic[r, s].keys():
            for k in data.rs_od_AirCanPath_dic[r, s][o, d]:
                M1.addConstr(
                    zeta_rs_C38_GRB[r, s] >= y_od_k_C36_GRB[o, d, k],
                    f"C11_market_({r},{s})_od_({o},{d})_k_{k}",
                )
    C12_market_rhs_dic = {}
    for r, s in data.rs_od_AirCanPath_dic.keys():
        C12_market_rhs_dic[r, s] = gp.LinExpr(0.0)
    for r, s in data.rs_od_AirCanPath_dic.keys():
        for o, d in data.rs_od_AirCanPath_dic[r, s].keys():
            for k in data.rs_od_AirCanPath_dic[r, s][o, d]:
                C12_market_rhs_dic[r, s].addTerms(1, y_od_k_C36_GRB[o, d, k])
    for r, s in zeta_rs_C38_GRB.keys():
        M1.addConstr(
            zeta_rs_C38_GRB[r, s] <= C12_market_rhs_dic[r, s],
            f"C12_market_({r},{s})",
        )
    M1.update()

    # C16–C17. Link itinerary decisions to candidate flight decisions.
    for i, j in data.CanAirLink_od_AirCanPath_dic.keys():
        for o, d in data.CanAirLink_od_AirCanPath_dic[i, j].keys():
            for k in data.CanAirLink_od_AirCanPath_dic[i, j][o, d]:
                C16_rhs = gp.LinExpr(0.0)
                C16_rhs.addTerms(1, y_od_k_C36_GRB[o, d, k])
                M1.addConstr(
                    x_a_C35_GRB[i, j] >= C16_rhs,
                    f"C16_a_({i},{j})_od_({o},{d})_k_{k}",
                )
    add_c17(M1, data.od_AirCanPath_CanAirlink_dic, x_a_C35_GRB, y_od_k_C36_GRB)
    M1.update()

    # C18–C22. Flight activation, frequency bounds and aircraft balance.
    M_18 = 70
    for i, j in data.CanAirLink_od_AirCanPath_dic.keys():
        M1.addConstr(
            w_a_C33_GRB[i, j] <= M_18 * x_a_C35_GRB[i, j],
            f"C18_w_a_({i},{j})_x_a_({i},{j})",
        )
    M1.update()
    for i, j in data.CanAirLink_od_AirCanPath_dic.keys():
        M1.addConstr(
            w_a_C33_GRB[i, j] >= x_a_C35_GRB[i, j],
            f"C19_w_a_({i},{j})_x_a_({i},{j})",
        )
    M1.update()
    if method == "m":
        for i, j in data.ExiAirlink_od_path_dic.keys():
            M1.addConstr(w_a_C33_GRB[i, j] <= 70, f"C20_a2_({i},{j})")
    else:
        for i, j in data.ExiAirlink_od_path_dic.keys():
            M1.addConstr(w_a_C33_GRB[i, j] <= 70, f"C20_a_({i},{j})")
    M1.update()
    if method == "m":
        for i, j in data.AirLink_od_AirPath_dic.keys():
            C20_RHS = gp.LinExpr(0.0)
            for p in data.P:
                C20_RHS.addTerms(1, w_a_p_C34_GRB[i, j, p])
            M1.addConstr(w_a_C33_GRB[i, j] == C20_RHS, f"C20_a_({i},{j})")
    else:
        for i, j in data.AirLink_od_AirPath_dic.keys():
            C21_RHS = gp.LinExpr(0.0)
            for p in data.P:
                C21_RHS.addTerms(1, w_a_p_C34_GRB[i, j, p])
            M1.addConstr(w_a_C33_GRB[i, j] == C21_RHS, f"C21_a_({i},{j})")
    M1.update()
    AirNode_set = data.Node_set
    for p in data.P:
        for node_i in AirNode_set:
            C22_LHS = gp.LinExpr(0.0)
            C22_RHS = gp.LinExpr(0.0)
            for i, j in data.AirLink_od_AirPath_dic.keys():
                if i == node_i:
                    C22_LHS.addTerms(1, w_a_p_C34_GRB[i, j, p])
                if j == node_i:
                    C22_RHS.addTerms(1, w_a_p_C34_GRB[i, j, p])
            M1.addConstr(C22_LHS == C22_RHS, f"C22_node_i_p_({node_i},{p})")
    M1.update()

    # C23–C25. Select the limiting air leg of each itinerary.
    M_C23 = 70
    C23_LHS_dic = {}
    C23_RHS_dic = {}
    for o, d in data.od_AirPath_Airlink_dic.keys():
        for k in data.od_AirPath_Airlink_dic[o, d].keys():
            C23_LHS_dic[o, d, k] = gp.LinExpr(0.0)
            C23_LHS_dic[o, d, k].addTerms(1, v_od_k_C32_GRB[o, d, k])
            for i, j in data.od_AirPath_Airlink_dic[o, d][k]:
                C23_RHS_dic[o, d, k, i, j] = gp.LinExpr(0.0)
                C23_RHS_dic[o, d, k, i, j].addTerms(1, w_a_C33_GRB[i, j])
                C23_RHS_dic[o, d, k, i, j].addTerms(
                    M_C23, miu_a_od_k_C39_GRB[i, j, o, d, k]
                )
                C23_RHS_dic[o, d, k, i, j].addConstant(-M_C23)
                M1.addConstr(
                    C23_LHS_dic[o, d, k] >= C23_RHS_dic[o, d, k, i, j],
                    f"C23_a_k_od_({i},{j},{k},{o},{d})",
                )
    C24_LHS_dic = {}
    C24_RHS_dic = {}
    for o, d in data.od_AirPath_Airlink_dic.keys():
        for k in data.od_AirPath_Airlink_dic[o, d].keys():
            C24_LHS_dic[o, d, k] = gp.LinExpr(0.0)
            C24_LHS_dic[o, d, k].addTerms(1, v_od_k_C32_GRB[o, d, k])
            for i, j in data.od_AirPath_Airlink_dic[o, d][k]:
                C24_RHS_dic[i, j] = gp.LinExpr(0.0)
                C24_RHS_dic[i, j].addTerms(1, w_a_C33_GRB[i, j])
                M1.addConstr(
                    C24_LHS_dic[o, d, k] <= C24_RHS_dic[i, j],
                    f"C24_a_k_od_({i},{j},{k},{o},{d})",
                )
    M1.update()
    C25_LHS_dic = {}
    for o, d in data.od_AirPath_Airlink_dic.keys():
        for k in data.od_AirPath_Airlink_dic[o, d].keys():
            C25_LHS_dic[o, d, k] = gp.LinExpr(0.0)
            for i, j in data.od_AirPath_Airlink_dic[o, d][k]:
                C25_LHS_dic[o, d, k].addTerms(1, miu_a_od_k_C39_GRB[i, j, o, d, k])
            M1.addConstr(
                C25_LHS_dic[o, d, k] == 1,
                f"C25_k_od_({k},{o},{d})",
            )
    M1.update()
    add_choice(
        M1, data, method, flow_od_k_GRB, u_od_k_C31_GRB, v_od_k_C32_GRB, y_od_k_C36_GRB
    )
    set_profit(M1, data, method, flow_od_k_GRB, z_i_h_C37_GRB, w_a_p_C34_GRB)
    M1.update()
