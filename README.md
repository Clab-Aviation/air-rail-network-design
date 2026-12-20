# Air-Rail Integrated Flight Network Design

**Clab · Research software**　|　[中文说明](docs/zh.md)　|　[Model guide](docs/model.md)　|　[Model validation](docs/validation.md)

在网络层面刻画民航与铁路的合作与竞争关系，从航空公司的视角建立航线规划的决策支持工具。成果发表在交通运输领域知名期刊*Transportation Research Part E: Logistics and Transportation Review*。

![Figure 2. Frequency links airline decisions to passenger utility, demand and capacity.](docs/figure-2.png)

## Start with a small example

Use **Python 3.12** in a clean environment. The [demo environment](requirements-demo.txt) uses **Gurobi 13.x** for the synthetic example and GitHub Actions. Run from the repository root.

```bash
python -m pip install -r requirements-demo.txt
python -m airrail --demo --method m --output runs/demo.json
python -m unittest discover -s tests -v
```

The synthetic round trip uses the same model builder as the research instance. The M example returns a weekly profit of **5,036.61**. Try `--method mc` and `--method mr` for the discrete formulations.

**Gurobi license.** The small example fits a current size-limited Gurobi license. The bundled license in the 12.0.3 wheel has expired. The full 21-city optimization requires a valid Gurobi license covering the model size. Configure it locally. Keep license files, keys and original data outside the repository.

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

For the original model fingerprints, use a separate Python 3.12 environment with **Gurobi 12.0.3** and a valid license for that release. Install the [pinned reference requirements](requirements.txt). Replace `DATA_DIR` with the [private input directory](docs/model.md#input-files). After installation, the commands verify M, run a short M solve and solve the relaxed approximation MR.

```bash
python -m pip install -r requirements.txt
python -m airrail --data "DATA_DIR" --method m --check --verify-lp
python -m airrail --data "DATA_DIR" --method m --threads 2 --seconds 60 --output runs/m.json --solution runs/m.sol
python -m airrail --data "DATA_DIR" --method mr --output runs/mr.json
```

Every full build checks the input digests, model dimensions and Gurobi fingerprint before optimization. `--verify-lp` also compares the exported formulation against the source snapshot. For solver results, read `status`, `incumbent`, `upper_bound` and `relative_gap` together. A time-limited run may have a feasible solution without a proof of optimality.

The [validation record](docs/validation.md) describes the three source comparisons and how to repeat them. Only the synthetic examples run on GitHub Actions.
