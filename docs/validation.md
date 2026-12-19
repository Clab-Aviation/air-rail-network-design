# CD network validation

## Rebuild from the authors’ private inputs

Use the 21-city version of the input directory that contains `23_data3.xlsx`, `candidate_flight.xlsx`, `cities_GDP.xlsx`, `城市编号映射.csv` and `od_path_link_dic.txt`. Keep the inputs outside version control. The converter checks the itinerary ordering against the path file.

```bash
python -m pip install -r requirements-cd.txt
python tools/convert_cd.py /path/to/inputs private/cd.json
python -m airrail private/cd.json --scale 3 --gap 0.000001 --seconds 150 --output runs/m.json
python -m airrail private/cd.json --scale 3 --legacy --gap 0.000001 --seconds 150
python -m airrail.compare private/cd.json --scales 1 1.5 2 2.5 3 --intervals 10 20 100 --legacy --seconds 300
```

The converter follows the gravity formula, including the negative power in the denominator, and fare/time calculations in `Nonconvex.py`. It scales demand before rounding. Default outside utility multipliers are 0.35 (rail) and 0.90 (competing airline). Override with `--rail` and `--other` during conversion. `MC.py` used 0.45 for rail and `MR_0315.py` scaled rounded demand. All methods here use the same scenario to isolate the effect of discretization.

## What was checked

The CD inputs produce 182 ordered markets and 72 directed flight legs. At S = 3 the converted demands, base and outside utilities, airline receipts, itinerary flight lists, candidate flight flags and costs matched the values built by `Nonconvex.py` for every entry. That script built 1,504 variables, including 560 binaries, 1,916 linear constraints and 182 quadratic MNL constraints. Section 6.2 reports 184 quadratic constraints. The discrepancy remains unresolved.

The default uses Eq. (6) for all required candidate flight legs. For a candidate with only existing flights we take activation to mean positive itinerary frequency. Every candidate air–air connection counts toward transfer service. The optional `--legacy` switch uses the historical C17 lower bound on the last candidate leg and counts only connections containing a candidate flight toward hub service. Six itineraries have two candidate legs. Two air–air connections have none. These choices affect the optimal network. The flag reproduces these network rules only. It does not restore older floating-point scaling or solver settings.

| S = 3, method M | HiGHS, integer frequencies | Gurobi 12.0.3, native nonlinear |
| --- | ---: | ---: |
| Default | 2,229,549.39 | 2,229,549.39 |
| Historical network rules | 2,017,973.89 | 2,017,973.89 |

The HiGHS tests used Python 3.13, NumPy 2.3.4 and SciPy 1.18.1 on Linux. Native tests used Python 3.12, NumPy 2.3.5 and SciPy 1.16.3 on Windows. The native Gurobi runs used two threads, a relative tolerance of 0.0001 and 45/60 second limits. Both returned optimal status within tolerance. With the default network, 20 slope intervals and S = 3, HiGHS yielded 2,140,561.57 for MC and 2,336,093.86 for MR.

## Comparison with the manuscript

| Demand scale | Table 1 Gurobi reference | M with historical rules, HiGHS |
| ---: | ---: | ---: |
| 1 | 339,717.59 | 340,810.38 |
| 1.5 | 693,485.56 | 693,445.47 |
| 2 | 1,092,085.61 | 1,091,583.63 |
| 2.5 | 1,647,875.40 | 1,646,697.60 |
| 3 | 2,018,489.85 | 2,017,973.89 |

These runs used a relative gap target of 1e-6. Section 6.2 allows a global bound as the comparison value. Differences can also arise from preprocessing, formulation and numerical tolerances. Their exact source has not been established. The software has been tested for solver consistency and does not claim exact replication of the published tables.
