# Model guide

[Home](../README.md) · [Validation](validation.md) · [中文说明](zh.md)

## Input files

Supply one directory with these five original 21-city files. The program reads them directly. No intermediate conversion is needed.

| File | Used for |
| --- | --- |
| `23_data3.xlsx` | Itinerary endpoints, transfers, leg modes and candidate flags |
| `candidate_flight.xlsx` | Candidate flight pairs, expanded in both directions |
| `cities_GDP.xlsx` | Population and GDP for the demand calculation |
| `城市编号映射.csv` | City-name to integer-ID mapping |
| `od_path_link_dic.txt` | Ordered itinerary legs by OD and itinerary key |

[inputs.py](../airrail/inputs.py) preserves the order of the input dictionaries. Key 1 denotes a candidate itinerary and key 2 an existing one. The reference instance contains 182 directed OD markets and 72 directed flight legs. The candidate workbook supplies the exclusion set used to classify existing flights.

## Read the code

Each model implements `add_choice` with the same arguments. Select a row to inspect the choice constraints. The two log terms use different approximation directions.

| Model | Implementation | Passenger choice |
| --- | --- | --- |
| M | [`model_m.py`](../airrail/model_m.py) | Exponential utility terms and quadratic flow bounds |
| MC | [`model_mc.py`](../airrail/model_mc.py) | Tangent intersections for log share and secants for log remaining share |
| MR | [`model_mr.py`](../airrail/model_mr.py) | Secant interpolation for log share and tangent outer approximation for log remaining share |

For shared constraints, start at `populate` in [model.py](../airrail/model.py). The labels below refer to the source code. Row names and variable order are preserved so that the LP exports can be compared directly.

| Source block | Function |
| --- | --- |
| C10, C13–C15 | Transfer service selection and capacity. `transfer_paths` includes air connections with at least one candidate air leg. |
| C11–C12 | Market activation |
| C16–C17 | Each candidate leg bounds itinerary activation from above. The last candidate leg in source order gives the lower bound in `add_c17`. |
| C18–C22 | Activation and frequency bounds, frequency by aircraft type, fleet balance |
| C23–C25 | Minimum flight frequency along an itinerary, with a selector for each itinerary–leg incidence |
| C26–C28 | Shared utility and outside options, followed by the selected model's choice constraints. |
| C30 | Passenger load versus seats by aircraft type |
| C9 | `set_profit` deducts transfer investments and flight operating costs from receipts on air legs. |

The 21-city M build retains 36 transfer itineraries and 220 frequency selectors. Candidate paths without candidate air legs have no C17 row. The code keeps the naming differences between the three source files.

## Source-specific settings

| Setting | M | MC | MR |
| --- | --- | --- | --- |
| Demand for unrounded base D | `round(3*D)` | `round(3*D)` | `3*round(D)` |
| Rail utility multiplier | 0.35 | 0.45 | 0.35 |
| Competing airline multiplier | 0.90 | 0.90 | 0.90 |
| Candidate utility penalty | 30 | 40 | 10 |
| Flow variable | Passengers | Share | Share |
| Threads | 64 | 64 | 64 |

The discrete formulations multiply shares by demand for both revenue and capacity. Each discrete model defines its own grid in its `add_choice` function. The CLI accepts time and thread overrides. A change in optimization limits can change the incumbent at termination.

## Output files

`--output runs/case.json` saves the status, model dimensions and solution summary. `--solution runs/case.sol` saves named variable values if an incumbent exists. Use a distinct path per run. Exit code 2 indicates a command error or a solve with no incumbent. `--check` returns `built` after a successful structural check and skips optimization.
