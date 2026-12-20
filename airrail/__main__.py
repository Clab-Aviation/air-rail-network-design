"""Command-line interface for the three Gurobi formulations."""

import argparse
import json
import math
from pathlib import Path

import gurobipy as gp

from .solve import BASELINE, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo", action="store_true", help="Synthetic two-city round trip"
    )
    group.add_argument(
        "--data", type=Path, help="Directory with the original 21-city input files"
    )
    parser.add_argument("--method", choices=BASELINE["models"], default="m")
    parser.add_argument(
        "--check", action="store_true", help="Build and check without optimizing"
    )
    parser.add_argument(
        "--verify-lp",
        action="store_true",
        help="Check the exported LP against the recorded SHA-256 digest",
    )
    parser.add_argument("--threads", type=int)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--output", type=Path, help="Local JSON summary")
    parser.add_argument(
        "--solution", type=Path, help="Write Gurobi variable values to a .sol file"
    )
    args = parser.parse_args()
    if args.seconds is not None and (
        args.seconds <= 0 or not math.isfinite(args.seconds)
    ):
        parser.error("--seconds must be positive and finite")
    if args.threads is not None and args.threads < 1:
        parser.error("--threads must be positive")
    if args.check and (args.solution or args.seconds or args.threads):
        parser.error("--check only builds the model. Omit solve options.")
    if args.solution and args.solution.suffix != ".sol":
        parser.error("--solution requires a .sol filename")
    if args.output and args.output.suffix != ".json":
        parser.error("--output requires a .json filename")
    try:
        report = run(
            args.method,
            args.data,
            check=args.check,
            verify_lp=args.verify_lp,
            seconds=args.seconds,
            threads=args.threads,
            solution=args.solution,
        )
        summary = json.dumps(report, indent=2, allow_nan=False)
        print(summary)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(summary + "\n", encoding="utf-8")
    except (OSError, ValueError, gp.GurobiError) as exc:
        parser.error(str(exc))
    return 0 if args.check or report["solutions"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
