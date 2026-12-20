"""A small, synthetic round trip using the same Gurobi builders as the CD case."""

from .inputs import Network


def round_trip() -> Network:
    legs = [(1, 2), (2, 1)]
    routes = {leg: {2: [leg]} for leg in legs}
    paths = {leg: {2} for leg in legs}
    reverse = {leg: {leg: {2}} for leg in legs}
    return Network(
        AirLink_od_AirPath_dic=reverse,
        CanAirLink_od_AirCanPath_dic={},
        CanFlightLeg_set=set(),
        CanLink_cost={},
        CanNode_investCost={},
        CanNode_od_AirCanPath_dic={},
        CanNode_set=set(),
        ExiAirlink_od_path_dic=reverse,
        ExistLink_cost={leg: {1: 500} for leg in legs},
        FlightLeg_AirCate_UnitCapa={(i, j, 1): 90 for i, j in legs},
        NodeServiceLevel_set={1, 2},
        Node_set={1, 2},
        P={1},
        Q_i_h_dic={},
        od_AirCanPath_CanAirlink_dic={},
        od_AirCanPath_dic={},
        od_AirExitPath_dic=paths,
        od_AirPath_Airlink_dic=routes,
        od_AirPath_dic=paths,
        od_AirPath_link_dic=routes,
        od_AirPath_price_dic={leg: {2: 100} for leg in legs},
        od_demand_dic={leg: 120 for leg in legs},
        rs_od_AirCanPath_dic={},
        u_od_k_dic={leg: {2: -1.0} for leg in legs},
    )
