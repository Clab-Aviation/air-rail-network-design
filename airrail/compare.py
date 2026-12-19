"""Compare share approximations at the same demand, network rules and solver limits."""

import argparse
import csv
import json
from pathlib import Path

from .solve import solve


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", type=Path)
    p.add_argument("--scales", nargs="+", type=float, default=[1.0])
    p.add_argument("--intervals", nargs="+", type=int, default=[20])
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--gap", type=float, default=1e-4)
    p.add_argument("--legacy", action="store_true")
    p.add_argument("--output", type=Path, default=Path("runs/comparison.csv"))
    args = p.parse_args()
    if args.case.resolve() == args.output.resolve():
        p.error("Output must differ from input")
    data = json.loads(args.case.read_text(encoding="utf-8-sig"))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    success = True
    with args.output.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "scale",
                "legacy",
                "method",
                "spacing",
                "intervals",
                "status",
                "profit",
                "upper_bound",
                "relative_gap",
            ]
        )
        grid = [
            (method, spacing, n)
            for n in args.intervals
            for spacing in ("uniform", "slope")
            for method in ("mc", "mr")
        ]
        for scale in args.scales:
            for method, spacing, n in [("m", "slope", 20), *grid]:
                r = solve(
                    data,
                    method=method,
                    spacing=spacing,
                    intervals=n,
                    scale=scale,
                    legacy=args.legacy,
                    seconds=args.seconds,
                    gap=args.gap,
                )
                sol = r["solution"]
                success &= sol is not None and r["status"] in {"optimal", "limit"}
                writer.writerow(
                    [
                        scale,
                        args.legacy,
                        method,
                        spacing if method != "m" else "",
                        n if method != "m" else "",
                        r["status"],
                        sol["profit"] if sol else "",
                        r["upper_bound"],
                        r["relative_gap"],
                    ]
                )
                stream.flush()
    return 0 if success else 2


if __name__ == "__main__":
    raise SystemExit(main())
