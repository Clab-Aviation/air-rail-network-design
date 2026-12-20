# Model validation

[Home](../README.md) · [Model guide](model.md) · [中文说明](zh.md)

## Reference builds

The links open the model-specific choice constraints. All three formulations use [the same network and profit code](../airrail/model.py). We built each model using the 21-city dataset and compared it with a separate run of the corresponding original script. The comparison used Python 3.12.14 on Windows, gurobipy 12.0.3, NumPy 2.3.5, pandas 3.0.1 and openpyxl 3.1.5.

| Model file | Variables | Binary | Linear | Quadratic | Exponential | Gurobi fingerprint |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [`model_m.py`](../airrail/model_m.py) | 1,504 | 560 | 1,916 | 182 | 182 | `94ea0738` |
| [`model_mc.py`](../airrail/model_mc.py) | 92,686 | 36,960 | 75,626 | 0 | 0 | `14a5210a` |
| [`model_mr.py`](../airrail/model_mr.py) | 56,468 | 18,760 | 57,790 | 0 | 0 | `dcfa9197` |

All three builds matched the corresponding source counts and fingerprints before presolve. Each LP file was byte-identical to the source export in this environment. [baseline.toml](../airrail/baseline.toml) records the source and input SHA-256 digests, the five counts in table order, fingerprints, LP digests and solver settings. The LP digest comparison normalizes CRLF to LF for portability.

## Repeat the checks

Install [the reference requirements](../requirements.txt) with a valid Gurobi 12.0.3 license. GitHub Actions uses a separate Gurobi 13.x environment solely for the synthetic tests. With the five original files in `DATA_DIR`, run

```bash
python -m airrail --data "DATA_DIR" --method m --check --verify-lp
python -m airrail --data "DATA_DIR" --method mc --check --verify-lp
python -m airrail --data "DATA_DIR" --method mr --check --verify-lp
```

The `source` field names the model file linked above. A successful check returns `status = built` and `matches_reference = true`. The LP is written to a temporary directory for comparison. On mismatch, confirm the exact file versions, interpreter, package versions and operating system before investigating individual rows. Reordering a workbook or changing the LP writer can affect the checks.

For local integration tests, set `AIRRAIL_DATA` to the private input directory and `AIRRAIL_SOURCE` to the directory containing the three original scripts. Then run `python -m unittest discover -s tests -v`. The source check reads file digests without executing the original scripts.

## Solve checks

The two-city example solved to Gurobi's optimal status for each method. Each 21-city model returned an incumbent in a separate 60-second, two-thread smoke test. All three full-instance runs reached the time limit. These checks establish model construction and solver execution only. Optimality and the reproduction of any specific experimental result require separate evidence.
