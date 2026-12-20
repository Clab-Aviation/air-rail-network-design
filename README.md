# Air-Rail Integrated Flight Network Design

**Clab · Research software**　|　[中文说明](docs/zh.md)　|　[Model guide](docs/model.md)　|　[Model validation](docs/validation.md)

The airline selects flight legs, aircraft frequencies and transfer services to maximize weekly profit. The three Gurobi models preserve the formulations in the research group's Python scripts.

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

## Choose a formulation

| Method | Group source | Formulation | Source time limit |
| --- | --- | --- | --- |
| `m` | `Nonconvex.py` | Exponential and quadratic choice constraints | 18,000 s |
| `mc` | `MC.py` | MC piecewise model | No explicit limit |
| `mr` | `MR_0315.py` | MR piecewise model | 18,000 s |

Read [network constraints and profit](airrail/model.py), [MC and MR constraints](airrail/choice.py), [input preparation](airrail/inputs.py) and [Gurobi execution](airrail/solve.py). The source scripts use different parameter settings. See the [model guide](docs/model.md) before comparing results.

![Figure 6. Discretization of the choice functions.](docs/figure-6.png)

## Run the 21-city instance

For the original model fingerprints, use a separate Python 3.12 environment with **Gurobi 12.0.3** and a valid license for that release. Install the [pinned reference requirements](requirements.txt). Replace `DATA_DIR` with the [private input directory](docs/model.md#input-files). The first command builds and verifies M. The second runs a short solve with explicit limits. The third uses the source settings for MR.

```bash
python -m pip install -r requirements.txt
python -m airrail --data "DATA_DIR" --method m --check --verify-lp
python -m airrail --data "DATA_DIR" --method m --threads 2 --seconds 60 --output runs/m.json --solution runs/m.sol
python -m airrail --data "DATA_DIR" --method mr --output runs/mr.json
```

Every full build checks the input digests, model dimensions and Gurobi fingerprint before optimization. `--verify-lp` also compares the exported formulation against the source snapshot. For solver results, read `status`, `incumbent`, `upper_bound` and `relative_gap` together. A time-limited run may have a feasible solution without a proof of optimality.

The [validation record](docs/validation.md) describes the three source comparisons and how to repeat them. Only the synthetic examples run on GitHub Actions.
