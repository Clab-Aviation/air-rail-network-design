# 21-city case study

[Home](../README.md) · [Model guide](model.md) · [中文说明](zh.md)

We use a network of 21 cities, 72 directed flight legs and 182 origin–destination markets to study how passenger choice affects flight frequencies and transfer services. The airline maximizes weekly profit after accounting for flight operating costs and investment in transfer services.

## Formulation sizes

The table reports Gurobi's counts before presolve for the full instance. Binary variables are included in the total variable count. Linear, quadratic and exponential constraints are reported separately.

| Formulation | Implementation | Variables | Binary | Linear | Quadratic | Exponential |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| M · Nonconvex model | [`model_m.py`](../airrail/model_m.py) | 1,504 | 560 | 1,916 | 182 | 182 |
| MC · Conservative approximation | [`model_mc.py`](../airrail/model_mc.py) | 92,686 | 36,960 | 75,626 | 0 | 0 |
| MR · Relaxed approximation | [`model_mr.py`](../airrail/model_mr.py) | 56,468 | 18,760 | 57,790 | 0 | 0 |

For each market, M uses one exponential constraint and one quadratic constraint to represent passenger choice. MC and MR replace these constraints with linear inequalities, interpolation weights and binary interval selectors. MC uses 200 intervals per market and MR uses 100. This accounts for the difference of 18,200 binary variables.

## Interpreting results

The [run instructions](../README.md#run-the-21-city-instance) save a JSON summary for each formulation.

| Field | Interpretation |
| --- | --- |
| `status` | How optimization ended. An `optimal` status means Gurobi proved optimality within its tolerances. |
| `incumbent` | Weekly profit of the best feasible solution found. A null value means no feasible solution was available at termination. |
| `upper_bound` | Upper bound on the maximum profit for the selected formulation, when available. |
| `relative_gap` | Relative optimality gap for that formulation. A value of 0.01 corresponds to 1%. |

The solver gap measures progress within one formulation. To interpret differences in profit across M, MC and MR, also consider the [demand rounding and utility parameters](model.md#parameter-settings).

For a detailed schedule, add `--solution runs/m.sol` to the M command. In the solution file, `w_a_p_` identifies flight frequencies by leg and aircraft type, `z_ih_C37_` identifies transfer service levels, and `flow_od_k_` gives itinerary passenger counts for M. MC and MR express flows as market shares.
