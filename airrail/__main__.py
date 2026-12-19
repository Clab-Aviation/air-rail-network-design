"""Solve a weekly flight network design scenario."""

import argparse
import json
from pathlib import Path

from .solve import solve


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", type=Path)
    p.add_argument("--method", choices=["m", "mc", "mr"], default="m")
    p.add_argument("--backend", choices=["highs", "gurobi", "native"], default="highs")
    p.add_argument("--spacing", choices=["uniform", "slope"], default="slope")
    p.add_argument("--intervals", type=int, default=20)
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--gap", type=float, default=1e-4)
    p.add_argument(
        "--legacy",
        action="store_true",
        help="Use historical C17 and transfer incidence",
    )
    p.add_argument("--output", type=Path)
    opts = vars(p.parse_args())
    case = opts.pop("case")
    out = opts.pop("output")
    if out and out.resolve() == case.resolve():
        p.error("Output must differ from input")
    try:
        result = solve(json.loads(case.read_text(encoding="utf-8-sig")), **opts)
    except (ValueError, KeyError, TypeError, OSError, ImportError) as exc:
        p.error(str(exc))
    except Exception as exc:
        if type(exc).__name__ == "GurobiError":
            p.error(f"{exc}. Check the Gurobi license or select --backend highs.")
        raise
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
    sol = result["solution"]
    print(
        json.dumps(
            dict(
                status=result["status"],
                profit=sol["profit"] if sol else None,
                upper_bound=result["upper_bound"],
                relative_gap=result["relative_gap"],
            ),
            allow_nan=False,
        )
    )
    return 0 if sol and result["status"] in ("optimal", "limit") else 2


if __name__ == "__main__":
    raise SystemExit(main())
