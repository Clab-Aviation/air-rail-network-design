# Air-Rail Integrated Flight Network Design

**Clab · Research software**　|　[中文说明](docs/zh.md)　|　[Validation and differences from the manuscript](docs/validation.md)

Which flights should an airline operate when rail can compete with its routes and feed its airports? This repository solves the weekly network design problem in Sections 4–5 of *Air-Rail Integrated Flight Network Design*. It chooses flights, aircraft frequencies and transfer services to maximize airline revenue less operating and transfer costs.

![Figure 2. Frequency links airline decisions to passenger utility, demand and capacity.](docs/figure-2.png)

*Figure 2 from the authors’ manuscript. Passenger demand responds to the schedule, while seat capacity limits the passengers carried.*

## Run the example

Use Python 3.12 or 3.13 in an isolated environment. From the repository root, run

```bash
python -m pip install -r requirements.txt
python -m airrail examples/demo.json --output runs/demo.json
python -m unittest discover -s tests -v
```

The example is synthetic. It has four directed flight legs, two aircraft types and eight markets. D connects to B by rail. Expected weekly profit is **189,639.25** with level 2 transfer service at B. SciPy includes the HiGHS solver.

## Compare the models

| Method | Choice constraint | Interpretation |
| --- | --- | --- |
| `m` | Exact logit share cap at each integer frequency | Reference model for one focal itinerary per OD |
| `mc` | Upper approximation of the inverse logit | Conservative feasible set |
| `mr` | Lower approximation of the inverse logit | Relaxation. Check exact MNL before using its flows |

```bash
python -m airrail examples/demo.json --method mc --spacing slope --intervals 100
python -m airrail.compare examples/demo.json --scales 1 1.5 2 2.5 3 --intervals 10 20 100
```

The second command writes `runs/comparison.csv` with one reference solve and both spacing schemes per scale and interval count. `--seconds` sets a per-solve limit. `--gap` sets the relative MIP tolerance (default 0.0001). A solver gap measures uncertainty within a formulation. The difference between MC and M measures approximation error when both are solved to optimality.

![Figure 6. Uniform spacing and equal increments in the log function.](docs/figure-6.png)

*Figure 6 from the manuscript. Use `uniform` for equal share intervals or `slope` for equal log increments.*

### Gurobi

With a valid license, install the tested version and run

```bash
python -m pip install gurobipy==12.0.3
python -m airrail examples/demo.json --backend native --method m
python -m airrail examples/demo.json --backend gurobi --method mr
```

`native` builds exponential and quadratic constraints for M. `gurobi` solves the same integer-frequency MILP as `highs`. Set the environment variable `TEST_GUROBI=1` to include the optional cross-solver test.

### Read the output

The CLI prints a summary. Use `--output` for the complete JSON. Inspect `status`, `upper_bound` and `relative_gap` before interpreting profit. A time-limited incumbent has status `limit`. If none exists, `solution` is null and the command exits with code 2. The solution lists weekly flights by aircraft type, service levels, itinerary frequencies, carried passengers, the exact MNL cap and a revenue/cost breakdown.

[Input format and equation map](docs/model.md) · [CD data conversion and checks](docs/validation.md)

This research version covers the single focal itinerary formulation. The two-candidate extension and the policy experiments in Section 7 are outside this implementation. The manuscript, commercial input tables, solver license and generated scenarios are excluded. Confirm redistribution rights before making the repository public.
