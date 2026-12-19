"""Convert the authors' local CD spreadsheets to a portable scenario. No data shipped."""

import argparse
import ast
import json
import math
from pathlib import Path

import pandas as pd

# City centroids from the reference scripts. The input mapping determines node IDs.
COORDS = {
    "Zunyi": (27.7255, 106.9274),
    "Chongqing": (29.5630, 106.5516),
    "Yan'an": (36.5957, 109.4867),
    "Shiyan": (32.6290, 110.7980),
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
    "Xiangyang": (32.0100, 112.1226),
    "Guiyang": (26.6470, 106.6302),
    "Ganzhou": (25.8311, 114.9359),
    "Sanming": (26.2639, 117.6390),
    "Chengdu": (30.5728, 104.0665),
    "Linfen": (36.0886, 111.5191),
    "Ordos": (39.6083, 109.7825),
    "Hohhot": (40.8415, 111.7510),
    "Tianjin": (39.0851, 117.1994),
}


def clean(value):
    return None if pd.isna(value) else value.replace("\u200b", "").strip() or None


def distance(i, j):
    a, b = map(math.radians, COORDS[i])
    c, d = map(math.radians, COORDS[j])
    h = (
        math.sin((c - a) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    )
    return 12742 * math.atan2(math.sqrt(h), math.sqrt(1 - h))


def demand(i, j, stats):
    """Keep the original negative exponent in the denominator. Scale before rounding."""
    a, b = COORDS[i]
    c, d = COORDS[j]
    km = 1.25 * math.hypot(
        (d - b) * 111 * math.cos(math.radians((a + c) / 2)), (c - a) * 111
    )
    p, g = stats[i]
    q, h = stats[j]
    return (
        math.exp(-5.8963)
        * p**0.4379
        * q**0.457
        * g**0.8955
        * h**0.8898
        / km ** (-0.6158)
    )


def fare(km):
    return round(math.log(150, km * 0.6) * km * 1.1 * 0.7, 2)


def convert(root, rail, other):
    mapping = pd.read_csv(root / "城市编号映射.csv")
    codes = dict(zip(mapping["城市名称"], mapping["编号"]))
    stats = {
        clean(i): (p, g) for i, p, g in pd.read_excel(root / "cities_GDP.xlsx").values
    }
    candidates = set()
    for i, j in pd.read_excel(root / "candidate_flight.xlsx").values:
        i, j = clean(i), clean(j)
        candidates.update([(i, j), (j, i)])
    links = ast.literal_eval(
        (root / "od_path_link_dic.txt").read_text(encoding="utf-8-sig")
    )
    paths = []
    flights = set()
    rows = pd.read_excel(root / "23_data3.xlsx")
    for row in rows.to_dict("records"):
        i = clean(row["Dep Airport Name"])
        j = clean(row["Arr Airport Name"])
        via = clean(row["Gateway1 Airport Name"])
        new = row["是否为候选"] == "是"
        legs = [(i, via), (via, j)] if via else [(i, j)]
        flags = [row["是否航段1"] == "是", row["是否航段2"] == "是"] if via else [True]
        if links[codes[i], codes[j]][1 if new else 2] != [
            (codes[a], codes[b]) for a, b in legs
        ]:
            raise ValueError(f"Path mismatch for {i} to {j}")
        air = [ab for ab, flag in zip(legs, flags) if flag]
        flights.update(air)
        air_km = sum(distance(*ab) for ab in air)
        rail_km = sum(distance(*ab) for ab, flag in zip(legs, flags) if not flag)
        revenue = round(fare(air_km * 1.2) * (0.9 if len(air) == 2 else 1), 2)
        price = round(revenue + rail_km * 1.6 * 0.31, 2)
        minutes = round(air_km * 1.3 / 580 * 60 + rail_km * 2 / 240 * 60)
        transfer = 0 if not via else (90 if len(air) == 2 else 120)
        utility = round(
            0.3896 - (0.0561 * price + 0.0458 * minutes + 0.0258 * transfer) / 6, 4
        )
        paths.append(
            dict(
                od=[i, j],
                air=air,
                candidate=new,
                demand=demand(i, j, stats),
                revenue=revenue,
                utility=utility,
                outside=[rail * utility, other * utility],
            )
        )
    if len(paths) != len(links) or not candidates <= flights:
        raise ValueError("Inconsistent market or flight lists")
    seats = [90, 180]
    legs = []
    for a, b in sorted(flights):
        km = round(distance(a, b) * 1.2)
        cost = [round((km + 520) * (s + 60) * 0.134) for s in seats]
        legs.append(dict(arc=[a, b], cost=cost, candidate=(a, b) in candidates))
    return dict(
        seats=seats,
        max_frequency=70,
        beta=0.015,
        levels=[[35, 28187 * 7], [70, 56380 * 7]],
        legs=legs,
        paths=paths,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rail", type=float, default=0.35)
    parser.add_argument("--other", type=float, default=0.9)
    args = parser.parse_args()
    scenario = convert(args.directory, args.rail, args.other)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(scenario, indent=2), encoding="utf-8")
    print(f"{len(scenario['legs'])} flight legs, {len(scenario['paths'])} markets")
