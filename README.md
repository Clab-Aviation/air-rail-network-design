# Air-Rail Integrated Flight Network Design

**Clab · Research software** | [Chinese guide](docs/zh.md) | [Model guide](docs/model.md) | [21-city case study](docs/validation.md)

We model how airlines and rail operators cooperate and compete across a transportation network. We use this model to develop a decision support tool for airline route planning. Our study was published in *Transportation Research Part E: Logistics and Transportation Review*, a leading journal in transportation research.

![Figure 2. Frequency links airline decisions to passenger utility, demand and capacity.](docs/figure-2.png)

## Start with a small example

We provide a synthetic round trip between two cities so readers can run the model without the research dataset. Use **Python 3.12** and the [Gurobi 13.x demo environment](requirements-demo.txt). Run the following commands from the repository root.

```bash
python -m pip install -r requirements-demo.txt
python -m airrail --demo --method m --output runs/demo.json
```

The expected weekly profit for this example is **5,036.61** under M. To run either approximation, change `--method m` to `--method mc` or `--method mr`.

The example fits within the limits of a valid size-limited Gurobi license.

## Nonconvex model M and its two approximations

**M** ([`model_m.py`](airrail/model_m.py), `--method m`) is the original nonconvex network design model. It represents multinomial logit passenger choice using exponential and quadratic constraints.

**MC** and **MR** approximate the passenger choice constraint in M. For an itinerary with market share α, the reformulation separates the log odds into two terms, ln(α) − ln(1 − α). Both approximations use piecewise linear functions for the first term and linear inequalities for the second.

| Approximation | Implementation | ln(α) | ln(1 − α) |
| --- | --- | --- | --- |
| **MC** · Conservative | [`model_mc.py`](airrail/model_mc.py) | Piecewise upper bound through tangent intersections | Secant lower bound |
| **MR** · Relaxed | [`model_mr.py`](airrail/model_mr.py) | Piecewise lower bound by secant interpolation | Tangent upper bound (outer approximation) |

Because the second term is subtracted, MC raises the left-hand side of the choice constraint and MR lowers it. The [model guide](docs/model.md) lists the parameter settings. The implementations share [network constraints and profit](airrail/model.py), [input preparation](airrail/inputs.py) and [Gurobi execution](airrail/solve.py).

![Figure 6. Discretization of the choice functions.](docs/figure-6.png)

## Run the 21-city instance

We study a network of 21 cities, 72 directed flight legs and 182 origin–destination markets. The [case study](docs/validation.md) gives the size of M and its two approximations.

**Data availability.** The research dataset is not distributed with this repository. Readers with access to the data can replace `DATA_DIR` with the directory containing the [five input files](docs/model.md#input-files).

Use a separate **Python 3.12** environment with **Gurobi 12.0.3** and a valid license for the full instance. Install the dependencies, then run the command for the formulation of interest.

```bash
python -m pip install -r requirements.txt
python -m airrail --data "DATA_DIR" --method m  --output runs/m.json
python -m airrail --data "DATA_DIR" --method mc --output runs/mc.json
python -m airrail --data "DATA_DIR" --method mr --output runs/mr.json
```

Results are saved in `runs/`. Each JSON file reports the solver status, best feasible objective, upper bound and relative gap. To inspect flight frequencies and transfer decisions, add `--solution runs/m.sol` to the M command. See [Interpreting results](docs/validation.md#interpreting-results) for details.
