"""Input preparation for the 21-city instance. Preserve OD and flight ordering."""

import ast
import math
from collections import defaultdict
from dataclasses import dataclass
from math import atan2, cos, log, radians, sin, sqrt
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass
class Network:
    """Indices and coefficients consumed by the Gurobi model."""

    AirLink_od_AirPath_dic: dict
    CanAirLink_od_AirCanPath_dic: dict
    CanFlightLeg_set: set
    CanLink_cost: dict
    CanNode_investCost: dict
    CanNode_od_AirCanPath_dic: dict
    CanNode_set: set
    ExiAirlink_od_path_dic: dict
    ExistLink_cost: dict
    FlightLeg_AirCate_UnitCapa: dict
    NodeServiceLevel_set: set
    Node_set: set
    P: set
    Q_i_h_dic: dict
    od_AirCanPath_CanAirlink_dic: dict
    od_AirCanPath_dic: dict
    od_AirExitPath_dic: dict
    od_AirPath_Airlink_dic: dict
    od_AirPath_dic: dict
    od_AirPath_link_dic: dict
    od_AirPath_price_dic: dict
    od_demand_dic: dict
    rs_od_AirCanPath_dic: dict
    u_od_k_dic: dict


def transfer_paths(CanNode_set, CanAirlink, od_AirCanPath_link_dic, Airlink):
    """Count only flight connections that contain a candidate air leg."""
    CanNode_od_AirCanPath_dic = {}
    for node in CanNode_set:
        node_dict = {}
        for link in CanAirlink:
            if node in link:
                for (o, d), path_dict in od_AirCanPath_link_dic.items():
                    for path_num, path_list in path_dict.items():
                        if link in path_list:
                            related_links = [
                                arc
                                for arc in path_list
                                if node in arc
                                and (arc in Airlink or (arc[1], arc[0]) in Airlink)
                            ]
                            if len(related_links) >= 2 and all(
                                (
                                    arc in Airlink or (arc[1], arc[0]) in Airlink
                                    for arc in related_links
                                )
                            ):
                                if (o, d) not in node_dict:
                                    node_dict[o, d] = set()
                                node_dict[o, d].add(path_num)
        CanNode_od_AirCanPath_dic[node] = node_dict
    return CanNode_od_AirCanPath_dic


def load_network(root: Path, method: str):
    """Read the authors' input files and compute model-specific demand."""

    # Market indices and the two distance conventions used by the source scripts.
    with open(root / "od_path_link_dic.txt", "r", encoding="utf-8") as f:
        od_path_link_dic = ast.literal_eval(f.read())
    OD_set = set(od_path_link_dic.keys())
    city_code = {
        "Chongqing": 1,
        "Ganzhou": 2,
        "Guiyang": 3,
        "Hohhot": 4,
        "Jingzhou": 5,
        "Linfen": 6,
        "Ordos": 7,
        "Quanzhou": 8,
        "Quzhou": 9,
        "Sanming": 10,
        "Shiyan": 11,
        "Taizhou": 12,
        "Tianjin": 13,
        "Wenzhou": 14,
        "Wuhu": 15,
        "Xiangyang": 16,
        "Xuzhou": 17,
        "Yan'an": 18,
        "Yancheng": 19,
        "Yangzhou": 20,
        "Zhengzhou": 21,
    }
    code_city = {v: k for k, v in city_code.items()}
    city_coords_cache = {
        "Zunyi": (27.7255, 106.9274),
        "Chongqing": (29.563, 106.5516),
        "Yan'an": (36.5957, 109.4867),
        "Shiyan": (32.629, 110.798),
        "Zhengzhou": (34.7466, 113.6253),
        "Quzhou": (28.9701, 118.8595),
        "Wenzhou": (27.9949, 120.6994),
        "Quanzhou": (24.8741, 118.6759),
        "Jingzhou": (30.3352, 112.2396),
        "Taizhou": (28.6588, 121.4228),
        "Xuzhou": (34.2058, 117.2841),
        "Yancheng": (33.3474, 120.1632),
        "Yangzhou": (32.3942, 119.4129),
        "Wuhu": (31.3269, 118.3765),
        "Xiangyang": (32.01, 112.1226),
        "Guiyang": (26.647, 106.6302),
        "Ganzhou": (25.8311, 114.9359),
        "Sanming": (26.2639, 117.639),
        "Chengdu": (30.5728, 104.0665),
        "Linfen": (36.0886, 111.5191),
        "Ordos": (39.6083, 109.7825),
        "Hohhot": (40.8415, 111.751),
        "Tianjin": (39.0851, 117.1994),
    }

    def get_city_coordinates(city_name):
        if city_name in city_coords_cache:
            return city_coords_cache[city_name]
        raise ValueError(f"未找到{city_name}的坐标信息")

    def calculate_distance(lat1, lng1, lat2, lng2):
        dx = (lng2 - lng1) * 111 * math.cos((lat1 + lat2) / 2 * math.pi / 180)
        dy = (lat2 - lat1) * 111
        return math.sqrt(dx**2 + dy**2) * 1.25

    city_df = pd.read_excel(root / "cities_GDP.xlsx")
    city_data = {}
    for _, row in city_df.iterrows():
        city = row["City"]
        city_data[city] = {"Pop": row["Pop"], "GDP": row["GDP"]}
    dist_matrix = {}
    for i in range(1, 22):
        for j in range(1, 22):
            if i == j:
                dist_matrix[i, j] = 0
            else:
                origin_city = code_city[i]
                dest_city = code_city[j]
                lat1, lng1 = get_city_coordinates(origin_city)
                lat2, lng2 = get_city_coordinates(dest_city)
                dist_matrix[i, j] = calculate_distance(lat1, lng1, lat2, lng2)

    def calculate_demand(origin, destination, dist):
        pop_i = city_data[origin]["Pop"]
        pop_j = city_data[destination]["Pop"]
        gdp_i = city_data[origin]["GDP"]
        gdp_j = city_data[destination]["GDP"]
        numerator = pop_i**0.4379 * pop_j**0.457 * gdp_i**0.8955 * gdp_j**0.8898
        denominator = dist ** (-0.6158)
        demand = np.exp(-5.8963) * (numerator / denominator)
        return demand

    od_demand_dic = {}

    # MR scales after rounding. M and MC scale before rounding.
    for od in OD_set:
        origin_code, dest_code = od
        origin_city = code_city[origin_code]
        dest_city = code_city[dest_code]
        distance = dist_matrix[origin_code, dest_code]
        if distance == 0:
            continue
        base = calculate_demand(origin_city, dest_city, distance)
        demand = int(round(base) * 3) if method == "mr" else int(round(base * 3))
        od_demand_dic[origin_code, dest_code] = demand

    # The original path keys identify candidates (1) and existing services (2).
    od_AirPath_dic = {}
    for od, path_dict in od_path_link_dic.items():
        key_types = set()
        if 1 in path_dict and path_dict[1]:
            key_types.add(1)
        if 2 in path_dict and path_dict[2]:
            key_types.add(2)
        if key_types:
            od_AirPath_dic[od] = key_types
    od_AirExitPath_dic = {k: {2} for k, v in od_AirPath_dic.items() if 2 in v}
    od_AirCanPath_dic = {k: {1} for k, v in od_AirPath_dic.items() if 1 in v}
    od_AirPath_link_dic = {}
    for od_pair, path_dict in od_path_link_dic.items():
        new_path_dict = {}
        path_numbers = sorted(path_dict.keys())
        if path_numbers:
            for num in path_numbers[:-2]:
                new_path_dict[num] = path_dict[num]
        od_AirPath_link_dic[od_pair] = new_path_dict
    od_AirExitPath_link_dic = {}
    for o, d in od_AirExitPath_dic.keys():
        od_AirExitPath_link_dic[o, d] = {}
        for k in od_AirExitPath_dic[o, d]:
            od_AirExitPath_link_dic[o, d][k] = []
            for a in od_path_link_dic[o, d][k]:
                od_AirExitPath_link_dic[o, d][k].append(a)
    od_AirCanPath_link_dic = {}
    for o, d in od_AirCanPath_dic.keys():
        od_AirCanPath_link_dic[o, d] = {}
        for k in od_AirCanPath_dic[o, d]:
            od_AirCanPath_link_dic[o, d][k] = []
            for a in od_path_link_dic[o, d][k]:
                od_AirCanPath_link_dic[o, d][k].append(a)

    # Build rail, candidate flight and existing flight sets in the original iteration order.
    def clean_city_name(name):
        if pd.isna(name):
            return None
        return str(name).strip().replace("\u200b", "").replace(" ", "")

    df = pd.read_excel(root / "23_data3.xlsx")
    Raillink = set()
    for _, row in df.iterrows():
        if pd.notna(row["Gateway1 Airport Name"]):
            dep = clean_city_name(row["Dep Airport Name"])
            arr = clean_city_name(row["Arr Airport Name"])
            gateway = clean_city_name(row["Gateway1 Airport Name"])
            dep_code = city_code[dep]
            arr_code = city_code[arr]
            gateway_code = city_code[gateway]
            if row["是否航段1"] == "否":
                Raillink.add((dep_code, gateway_code))
            if row["是否航段2"] == "否":
                Raillink.add((gateway_code, arr_code))
    od_AirPath_Airlink_dic = {}
    for od_pair, path_dict in od_AirPath_link_dic.items():
        od_AirPath_Airlink_dic[od_pair] = {}
        for path_num, links in path_dict.items():
            filtered_links = [link for link in links if link not in Raillink]
            if filtered_links:
                od_AirPath_Airlink_dic[od_pair][path_num] = filtered_links
    city_mapping_df = pd.read_csv(root / "城市编号映射.csv")
    city_code = dict(zip(city_mapping_df["城市名称"], city_mapping_df["编号"]))
    df = pd.read_excel(root / "candidate_flight.xlsx")
    CanAirlink = set()
    for _, row in df.iterrows():
        dep = clean_city_name(row["Dep city"])
        arr = clean_city_name(row["Arr city"])
        if (
            pd.notna(dep)
            and pd.notna(arr)
            and (dep in city_code)
            and (arr in city_code)
        ):
            dep_code = city_code[dep]
            arr_code = city_code[arr]
            CanAirlink.add((dep_code, arr_code))
    CanAirlink |= {(arr, dep) for dep, arr in CanAirlink}
    od_AirCanPath_CanAirlink_dic = {}
    for od_pair, path_dict in od_AirCanPath_link_dic.items():
        temp_dict = {}
        for path_num, links in path_dict.items():
            filtered_links = [link for link in links if link in CanAirlink]
            if filtered_links:
                temp_dict[path_num] = filtered_links
        if temp_dict:
            od_AirCanPath_CanAirlink_dic[od_pair] = temp_dict

    # The candidate workbook supplies the same exclusion set as the server literal.
    allowed_pairs = CanAirlink
    df = pd.read_excel(root / "23_data3.xlsx")
    ExiAirlink = set()
    for _, row in df.iterrows():
        dep = clean_city_name(row["Dep Airport Name"])
        arr = clean_city_name(row["Arr Airport Name"])
        gateway = clean_city_name(row["Gateway1 Airport Name"])
        dep_code = city_code[dep]
        arr_code = city_code[arr]
        if pd.isna(gateway):
            od_pair = (dep_code, arr_code)
            if od_pair not in allowed_pairs:
                ExiAirlink.add(od_pair)
        else:
            gateway_code = city_code[gateway]
            if row["是否航段1"] == "是":
                seg1 = (dep_code, gateway_code)
                if seg1 not in allowed_pairs:
                    ExiAirlink.add(seg1)
            if row["是否航段2"] == "是":
                seg2 = (gateway_code, arr_code)
                if seg2 not in allowed_pairs:
                    ExiAirlink.add(seg2)
    od_Airpath_ExiAirlink_dic = {}
    for od_pair, path_dict in od_AirPath_link_dic.items():
        temp_dict = {}
        for path_num, links in path_dict.items():
            filtered_links = [link for link in links if link in ExiAirlink]
            if filtered_links:
                temp_dict[path_num] = filtered_links
        if temp_dict:
            od_Airpath_ExiAirlink_dic[od_pair] = temp_dict
    Airlink = ExiAirlink.union(CanAirlink)
    od_AirCanPath_Airlink_dic = {}
    for od_pair, path_dict in od_AirCanPath_link_dic.items():
        od_AirCanPath_Airlink_dic[od_pair] = {}
        for path_num, links in path_dict.items():
            filtered_links = [link for link in links if link in Airlink]
            if filtered_links:
                od_AirCanPath_Airlink_dic[od_pair][path_num] = filtered_links
    od_path_node_dic = {}
    for o, d in od_path_link_dic.keys():
        od_path_node_dic[o, d] = {}
        for k in od_path_link_dic[o, d].keys():
            od_path_node_dic[o, d][k] = set()
    for o, d in od_path_node_dic.keys():
        for k in od_path_node_dic[o, d].keys():
            for i, j in od_path_link_dic[o, d][k]:
                od_path_node_dic[o, d][k].add(i)
                od_path_node_dic[o, d][k].add(j)
    od_path_seq_node_dic = {}
    for o, d in od_path_link_dic.keys():
        od_path_seq_node_dic[o, d] = {}
        for k in od_path_link_dic[o, d]:
            nodes = []
            for link in od_path_link_dic[o, d][k]:
                if not nodes or nodes[-1] != link[0]:
                    nodes.append(link[0])
                if not nodes or nodes[-1] != link[1]:
                    nodes.append(link[1])
            od_path_seq_node_dic[o, d][k] = nodes
    od_AirCanPath_node_dic = {}
    for o, d in od_AirCanPath_link_dic.keys():
        od_AirCanPath_node_dic[o, d] = {}
        for k in od_AirCanPath_link_dic[o, d].keys():
            nodes = []
            for link in od_AirCanPath_link_dic[o, d][k]:
                if not nodes or nodes[-1] != link[0]:
                    nodes.append(link[0])
                if not nodes or nodes[-1] != link[1]:
                    nodes.append(link[1])
            od_AirCanPath_node_dic[o, d][k] = nodes
    od_AirPath_rs_dic = {}
    for o, d in od_AirPath_dic.keys():
        od_AirPath_rs_dic[o, d] = {}
        for k in od_path_seq_node_dic[o, d].keys():
            if k in od_AirPath_dic[o, d]:
                nodes = od_path_seq_node_dic[o, d][k]
                markets = []
                for i in range(len(nodes)):
                    for j in range(i + 1, len(nodes)):
                        pair = (nodes[i], nodes[j])
                        if i == 0 and j == len(nodes) - 1 or pair not in Raillink:
                            markets.append(pair)
                od_AirPath_rs_dic[o, d][k] = markets
    od_AirCanPath_rs_dic = {}
    for o, d in od_AirCanPath_dic.keys():
        od_AirCanPath_rs_dic[o, d] = {}
        for k in od_path_seq_node_dic[o, d].keys():
            if k in od_AirCanPath_dic[o, d]:
                nodes = od_path_seq_node_dic[o, d][k]
                markets = []
                for i in range(len(nodes)):
                    for j in range(i + 1, len(nodes)):
                        pair = (nodes[i], nodes[j])
                        is_origin_destination = i == 0 and j == len(nodes) - 1
                        if is_origin_destination:
                            markets.append(pair)
                        elif pair not in Raillink.union(ExiAirlink):
                            markets.append(pair)
                od_AirCanPath_rs_dic[o, d][k] = markets
    rs_od_AirPath_dic = {}
    if method == "m":
        for (o, d), path_dict in od_AirPath_rs_dic.items():
            for k, links in path_dict.items():
                for r, s in links:
                    if (r, s) not in rs_od_AirPath_dic:
                        rs_od_AirPath_dic[r, s] = {}
                    if (o, d) not in rs_od_AirPath_dic[r, s]:
                        rs_od_AirPath_dic[r, s][o, d] = set()
                    rs_od_AirPath_dic[r, s][o, d].add(k)
    else:
        for (o, d), path_dict in od_AirPath_rs_dic.items():
            for k, links in path_dict.items():
                for r, s in links:
                    if (r, s) not in Raillink:
                        if (r, s) not in rs_od_AirPath_dic:
                            rs_od_AirPath_dic[r, s] = {}
                        if (o, d) not in rs_od_AirPath_dic[r, s]:
                            rs_od_AirPath_dic[r, s][o, d] = set()
                        rs_od_AirPath_dic[r, s][o, d].add(k)
    od_AirCanPath_dic = defaultdict(set, od_AirCanPath_dic)
    rs_od_AirCanPath_dic = {}
    for (o, d), path_dict in od_AirCanPath_rs_dic.items():
        for k, links in path_dict.items():
            for r, s in links:
                if (r, s) not in rs_od_AirCanPath_dic:
                    rs_od_AirCanPath_dic[r, s] = {}
                if (o, d) not in rs_od_AirCanPath_dic[r, s]:
                    rs_od_AirCanPath_dic[r, s][o, d] = set()
                rs_od_AirCanPath_dic[r, s][o, d].add(k)

    # Reverse indices for itinerary and flight incidence.
    link_od_path_dic = defaultdict(dict)
    for (o, d), paths in od_path_link_dic.items():
        for k, links in paths.items():
            for i, j in links:
                if (o, d) not in link_od_path_dic[i, j]:
                    link_od_path_dic[i, j][o, d] = set()
                link_od_path_dic[i, j][o, d].add(k)
    link_od_path_dic = dict(link_od_path_dic)
    AirLink_od_AirPath_dic = defaultdict(dict)
    for (o, d), paths in od_AirPath_Airlink_dic.items():
        for k, links in paths.items():
            for i, j in links:
                if (o, d) not in AirLink_od_AirPath_dic[i, j]:
                    AirLink_od_AirPath_dic[i, j][o, d] = set()
                AirLink_od_AirPath_dic[i, j][o, d].add(k)
    AirLink_od_AirPath_dic = dict(AirLink_od_AirPath_dic)
    ExiAirlink_od_path_dic = defaultdict(dict)
    for (o, d), paths in od_Airpath_ExiAirlink_dic.items():
        for k, links in paths.items():
            for i, j in links:
                if (o, d) not in ExiAirlink_od_path_dic[i, j]:
                    ExiAirlink_od_path_dic[i, j][o, d] = set()
                ExiAirlink_od_path_dic[i, j][o, d].add(k)
    ExiAirlink_od_path_dic = dict(ExiAirlink_od_path_dic)
    CanAirLink_od_AirCanPath_dic = defaultdict(dict)
    for (o, d), paths in od_AirCanPath_CanAirlink_dic.items():
        for k, links in paths.items():
            for i, j in links:
                if (o, d) not in CanAirLink_od_AirCanPath_dic[i, j]:
                    CanAirLink_od_AirCanPath_dic[i, j][o, d] = set()
                CanAirLink_od_AirCanPath_dic[i, j][o, d].add(k)
    CanAirLink_od_AirCanPath_dic = dict(CanAirLink_od_AirCanPath_dic)

    # Transfer airports, service levels and daily capacities.
    Node_set = set()
    for key in link_od_path_dic.keys():
        Node_set.add(key[0])
        Node_set.add(key[1])

    def process_airport_data(file_path):
        df = pd.read_excel(file_path)
        gateway_names = set()
        for index, row in df.iterrows():
            if (
                row.get("是否为候选") == "是"
                and row.get("是否航段1") == "是"
                and (row.get("是否航段2") == "是")
            ):
                gateway_name = row.get("Gateway1 Airport Name")
                if pd.notna(gateway_name):
                    cleaned_name = gateway_name.replace("\u200b", "").strip()
                    gateway_names.add(cleaned_name)
        result = {name: city_code.get(name, -1) for name in gateway_names}
        return result

    result = process_airport_data(root / "23_data3.xlsx")
    CanNode_set = set()
    for name, code in sorted(result.items(), key=lambda x: x[1]):
        CanNode_set.add(code)
    NodeServiceLevel_set = {1, 2}
    P = {1, 2}
    Q_i_h_dic = {}
    for i in CanNode_set:
        Q_i_h_dic[i] = {}
        for h in NodeServiceLevel_set:
            if h == 1:
                Q_i_h_dic[i][h] = 5
            elif h == 2:
                Q_i_h_dic[i][h] = 10

    CanNode_od_AirCanPath_dic = transfer_paths(
        CanNode_set, CanAirlink, od_AirCanPath_link_dic, Airlink
    )

    # Passenger fares include the rail component.
    def haversine(city1, city2):
        coord1 = get_city_coordinates(city1)
        coord2 = get_city_coordinates(city2)
        lat1, lon1 = coord1
        lat2, lon2 = coord2
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return 6371.0 * c

    def fare_city(city_name):
        if pd.isna(city_name):
            return city_name
        return city_name.replace("\u200b", "").strip()

    def calculate_airfare(distance):
        if distance <= 0:
            return 0
        try:
            price = log(150, distance * 0.6) * distance * 1.1 * 0.7
            return round(price, 2)
        except ValueError:
            return 0

    def calculate_direct_fare(origin_city, destination_city):
        distance = haversine(origin_city, destination_city) * 1.2
        return calculate_airfare(distance)

    def calculate_combined_fare(
        origin_city, transfer_city, destination_city, is_leg1, is_leg2
    ):
        distance1 = haversine(origin_city, transfer_city)
        distance2 = haversine(transfer_city, destination_city)
        if is_leg1 == "是" and is_leg2 == "是":
            total_distance = (distance1 + distance2) * 1.2
            fare = calculate_airfare(total_distance) * 0.9
            return round(fare, 2)
        fare1 = (
            calculate_airfare(distance1 * 1.2)
            if is_leg1 == "是"
            else distance1 * 1.6 * 0.31
        )
        fare2 = (
            calculate_airfare(distance2 * 1.2)
            if is_leg2 == "是"
            else distance2 * 1.6 * 0.31
        )
        return round(fare1 + fare2, 2)

    def passenger_fare(row):
        origin_city = fare_city(row["Dep Airport Name"])
        destination_city = fare_city(row["Arr Airport Name"])
        origin_code = city_code.get(origin_city, 0)
        destination_code = city_code.get(destination_city, 0)
        is_candidate = row["是否为候选"] == "是"
        if pd.isna(row["Gateway1 Airport Name"]) or row["Gateway1 Airport Name"] == "":
            fare = calculate_direct_fare(origin_city, destination_city)
            key = (origin_code, destination_code)
            value = {1: fare} if is_candidate else {2: fare}
            return {key: value}
        transfer_city = fare_city(row["Gateway1 Airport Name"])
        is_leg1 = row["是否航段1"]
        is_leg2 = row["是否航段2"]
        fare = calculate_combined_fare(
            origin_city, transfer_city, destination_city, is_leg1, is_leg2
        )
        key = (origin_code, destination_code)
        value = {1: fare} if is_candidate else {2: fare}
        return {key: value}

    def passenger_prices():
        df = pd.read_excel(root / "23_data3.xlsx")
        required_columns = [
            "Dep Airport Name",
            "是否航段1",
            "Gateway1 Airport Name",
            "是否航段2",
            "Arr Airport Name",
            "是否为候选",
        ]
        if not all((col in df.columns for col in required_columns)):
            raise ValueError("Excel文件中缺少必要的列")
        for col in ["Dep Airport Name", "Gateway1 Airport Name", "Arr Airport Name"]:
            df[col] = df[col].apply(fare_city)
        od_Path_price_dic = {}
        for _, row in df.iterrows():
            if pd.isna(row["Dep Airport Name"]) or pd.isna(row["Arr Airport Name"]):
                continue
            itinerary_result = passenger_fare(row)
            for key, value in itinerary_result.items():
                if key in od_Path_price_dic:
                    od_Path_price_dic[key].update(value)
                else:
                    od_Path_price_dic[key] = value
        return od_Path_price_dic

    od_Path_price_dic = passenger_prices()

    # Weekly transfer investment and flight costs by aircraft type.
    CanNode_investCost = {key: {1: 28187, 2: 56380} for key in CanNode_set}

    def calculate_distances():
        code_to_city = {v: k for k, v in city_code.items()}
        CanAirlink_distance = {}
        ExiAirlink_distance = {}
        for pair in CanAirlink:
            city1 = code_to_city[pair[0]]
            city2 = code_to_city[pair[1]]
            distance = haversine(city1, city2) * 1.2
            CanAirlink_distance[pair] = round(distance)
        for pair in ExiAirlink:
            city1 = code_to_city[pair[0]]
            city2 = code_to_city[pair[1]]
            distance = haversine(city1, city2) * 1.2
            ExiAirlink_distance[pair] = round(distance)
        return (CanAirlink_distance, ExiAirlink_distance)

    CanAirlink_distance, ExiAirlink_distance = calculate_distances()

    def calculate(distance, gamma1, seat, gamma2, gamma3):
        return (distance + gamma1) * (seat + gamma2) * gamma3

    gamma1 = 520
    gamma2 = 60
    gamma3 = 0.134
    seat1 = 90
    seat2 = 180
    CanLink_cost = {}
    for link in CanAirlink_distance:
        distance = CanAirlink_distance[link]
        cost1 = calculate(distance, gamma1, seat1, gamma2, gamma3)
        cost2 = calculate(distance, gamma1, seat2, gamma2, gamma3)
        CanLink_cost[link] = {1: round(cost1, 0), 2: round(cost2, 0)}
    ExistLink_cost = {}
    for link in ExiAirlink_distance:
        distance = ExiAirlink_distance[link]
        cost1 = calculate(distance, gamma1, seat1, gamma2, gamma3)
        cost2 = calculate(distance, gamma1, seat2, gamma2, gamma3)
        ExistLink_cost[link] = {1: round(cost1, 0), 2: round(cost2, 0)}
    CanFlightLeg_set = set()
    for leg in CanAirLink_od_AirCanPath_dic.keys():
        CanFlightLeg_set.add(leg)
    c_a_p_dic = {90, 180}
    c_a_p_list = sorted(list(c_a_p_dic))
    FlightLeg_AirCate_UnitCapa = {}
    for i, j in AirLink_od_AirPath_dic.keys():
        for p in P:
            FlightLeg_AirCate_UnitCapa[i, j, p] = c_a_p_list[p - 1]

    # Travel times and base utilities.
    def calculate_flight_time(distance):
        return distance * 1.3 / 580 * 60

    def calculate_train_time(distance):
        return distance * 2 / 240 * 60

    def calculate_direct_time(origin_city, destination_city, is_flight=True):
        distance = haversine(origin_city, destination_city)
        if is_flight:
            return calculate_flight_time(distance)
        else:
            return calculate_train_time(distance)

    def calculate_combined_time(
        origin_city, transfer_city, destination_city, is_leg1, is_leg2
    ):
        distance1 = haversine(origin_city, transfer_city)
        distance2 = haversine(transfer_city, destination_city)
        if is_leg1 == "是":
            time1 = calculate_flight_time(distance1)
        else:
            time1 = calculate_train_time(distance1)
        if is_leg2 == "是":
            time2 = calculate_flight_time(distance2)
        else:
            time2 = calculate_train_time(distance2)
        return time1 + time2

    def travel_time_for(row):
        origin_city = fare_city(row["Dep Airport Name"])
        destination_city = fare_city(row["Arr Airport Name"])
        origin_code = city_code[origin_city]
        destination_code = city_code[destination_city]
        is_candidate = row["是否为候选"] == "是"
        transfer_city = fare_city(row["Gateway1 Airport Name"])
        if (
            pd.isna(transfer_city)
            or transfer_city == ""
            or (pd.isna(row["是否航段1"]) and pd.isna(row["是否航段2"]))
        ):
            travel_time = calculate_direct_time(origin_city, destination_city)
            key = (origin_code, destination_code)
            value = {1: round(travel_time)} if is_candidate else {2: round(travel_time)}
            return {key: value}
        is_leg1 = row["是否航段1"]
        is_leg2 = row["是否航段2"]
        travel_time = calculate_combined_time(
            origin_city, transfer_city, destination_city, is_leg1, is_leg2
        )
        key = (origin_code, destination_code)
        value = {1: round(travel_time)} if is_candidate else {2: round(travel_time)}
        return {key: value}

    def collect_itineraries(process_itinerary):
        df = pd.read_excel(root / "23_data3.xlsx")
        required_columns = [
            "Dep Airport Name",
            "是否航段1",
            "Gateway1 Airport Name",
            "是否航段2",
            "Arr Airport Name",
            "是否为候选",
        ]
        if not all((col in df.columns for col in required_columns)):
            raise ValueError("Excel文件中缺少必要的列")
        values_by_od = {}
        for _, row in df.iterrows():
            origin_city = fare_city(row["Dep Airport Name"])
            destination_city = fare_city(row["Arr Airport Name"])
            if pd.isna(origin_city) or pd.isna(destination_city):
                continue
            itinerary_result = process_itinerary(row)
            for key, value in itinerary_result.items():
                if key in values_by_od:
                    values_by_od[key].update(value)
                else:
                    values_by_od[key] = value
        return values_by_od

    od_AirPath_Trtime_dic = collect_itineraries(travel_time_for)

    def process_path_dict(path_dict, airlink_set):
        result_dict = {}
        for od_pair, path_options in path_dict.items():
            processed_options = {}
            for option_num, path_list in path_options.items():
                if len(path_list) == 1:
                    processed_options[option_num] = 0
                elif len(path_list) == 2:
                    first_in = path_list[0] in airlink_set
                    second_in = path_list[1] in airlink_set
                    if first_in and second_in:
                        processed_options[option_num] = 90
                    elif first_in or second_in:
                        processed_options[option_num] = 120
            result_dict[od_pair] = processed_options
        return result_dict

    od_AirPath_Transfer_time_dic = process_path_dict(od_AirPath_link_dic, Airlink)

    def calculate_u_od_k(ticket_price, travel_time, transfer_time):
        return (
            -0.0561 / 6 * ticket_price
            - 0.0458 / 6 * travel_time
            - 0.0258 / 6 * transfer_time
            + 0.3896
        )

    u_od_k_dic = {}
    for od_pair in od_Path_price_dic.keys():
        u_od_k_dic[od_pair] = {}
        path_options = od_Path_price_dic[od_pair]
        for path_num in path_options.keys():
            ticket_price = od_Path_price_dic[od_pair].get(path_num, 0)
            travel_time = od_AirPath_Trtime_dic[od_pair].get(path_num, 0)
            transfer_time = od_AirPath_Transfer_time_dic[od_pair].get(path_num, 0)
            u_od_k = calculate_u_od_k(ticket_price, travel_time, transfer_time)
            u_od_k_dic[od_pair][path_num] = round(u_od_k, 4)

    # The objective uses airline receipts for the air legs.
    def calculate_Aircombined_fare(
        origin_city, transfer_city, destination_city, is_leg1, is_leg2
    ):
        distance1 = haversine(origin_city, transfer_city)
        distance2 = haversine(transfer_city, destination_city)
        if is_leg1 == "是" and is_leg2 == "是":
            total_distance = (distance1 + distance2) * 1.2
            fare = calculate_airfare(total_distance) * 0.9
            return round(fare, 2)
        fare = 0
        if is_leg1 == "是":
            fare += calculate_airfare(distance1 * 1.2)
        if is_leg2 == "是":
            fare += calculate_airfare(distance2 * 1.2)
        return round(fare, 2)

    def airline_fare(row):
        origin_city = fare_city(row["Dep Airport Name"])
        destination_city = fare_city(row["Arr Airport Name"])
        origin_code = city_code[origin_city]
        destination_code = city_code[destination_city]
        is_candidate = row["是否为候选"] == "是"
        if (
            pd.isna(row["Gateway1 Airport Name"])
            or fare_city(row["Gateway1 Airport Name"]) == ""
        ):
            fare = calculate_direct_fare(origin_city, destination_city)
            key = (origin_code, destination_code)
            value = {1: fare} if is_candidate else {2: fare}
            return {key: value}
        transfer_city = fare_city(row["Gateway1 Airport Name"])
        is_leg1 = row["是否航段1"]
        is_leg2 = row["是否航段2"]
        fare = calculate_Aircombined_fare(
            origin_city, transfer_city, destination_city, is_leg1, is_leg2
        )
        key = (origin_code, destination_code)
        value = {1: fare} if is_candidate else {2: fare}
        return {key: value}

    od_AirPath_price_dic = collect_itineraries(airline_fare)
    return Network(
        AirLink_od_AirPath_dic=AirLink_od_AirPath_dic,
        CanAirLink_od_AirCanPath_dic=CanAirLink_od_AirCanPath_dic,
        CanFlightLeg_set=CanFlightLeg_set,
        CanLink_cost=CanLink_cost,
        CanNode_investCost=CanNode_investCost,
        CanNode_od_AirCanPath_dic=CanNode_od_AirCanPath_dic,
        CanNode_set=CanNode_set,
        ExiAirlink_od_path_dic=ExiAirlink_od_path_dic,
        ExistLink_cost=ExistLink_cost,
        FlightLeg_AirCate_UnitCapa=FlightLeg_AirCate_UnitCapa,
        NodeServiceLevel_set=NodeServiceLevel_set,
        Node_set=Node_set,
        P=P,
        Q_i_h_dic=Q_i_h_dic,
        od_AirCanPath_CanAirlink_dic=od_AirCanPath_CanAirlink_dic,
        od_AirCanPath_dic=od_AirCanPath_dic,
        od_AirExitPath_dic=od_AirExitPath_dic,
        od_AirPath_Airlink_dic=od_AirPath_Airlink_dic,
        od_AirPath_dic=od_AirPath_dic,
        od_AirPath_link_dic=od_AirPath_link_dic,
        od_AirPath_price_dic=od_AirPath_price_dic,
        od_demand_dic=od_demand_dic,
        rs_od_AirCanPath_dic=rs_od_AirCanPath_dic,
        u_od_k_dic=u_od_k_dic,
    )
