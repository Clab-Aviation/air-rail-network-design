# 空铁联运航线网络设计

[项目主页](../README.md) · [模型说明](model.md) · [模型核验](validation.md)

本仓库以课题组服务器上的三份 Python 脚本为基准，仅使用 **Gurobi**。建议使用 Python 3.12 和独立虚拟环境。完整算例需要可求解相应规模的有效 Gurobi 许可。请在本机配置许可，原始数据和许可文件均不随仓库分发。

## 查看代码

| 文件 | 用途 |
| --- | --- |
| [`model_m.py`](../airrail/model_m.py) | M 原始非凸模型，包含指数函数和二次客流约束 |
| [`model_mc.py`](../airrail/model_mc.py) | MC 保守模型，用切线交点构造分段线性上估计，用割线构造下估计 |
| [`model_mr.py`](../airrail/model_mr.py) | MR 松弛模型，采用割线插值和切线外逼近 |
| [`model.py`](../airrail/model.py) | 三个模型共用的变量、网络约束和利润函数。`populate` 负责组装模型，`set_profit` 定义利润 |
| [inputs.py](../airrail/inputs.py) | 读取原始文件，计算需求、票价、效用、成本，筛选中转行程 |
| [solve.py](../airrail/solve.py) | 校验模型、调用 Gurobi、输出目标值、上界和求解间隙 |
| [baseline.toml](../airrail/baseline.toml) | 原始脚本和输入的文件摘要、模型指纹、规模、求解参数 |
| [demo.py](../airrail/demo.py) | 双向直飞的虚拟算例，无需课题组数据 |
| [test_solver.py](../tests/test_solver.py) | C17、中转范围、示例求解、时限状态及完整模型核验 |

## 先运行示例

虚拟算例与 GitHub 自动测试使用 Gurobi 13.x。请在仓库根目录执行以下命令。主模型的示例利润约为 **5,036.61**。

```bash
python -m pip install -r requirements-demo.txt
python -m airrail --demo --method m
python -m unittest discover -s tests -v
```

## 运行课题组算例

原始模型使用 **Gurobi 12.0.3**。该安装包自带的小规模许可已过期。请在单独的 Python 3.12 环境中安装原版依赖，并配置支持该版本和模型规模的有效许可。

将 `DATA_DIR` 替换为存放 `23_data3.xlsx`、`candidate_flight.xlsx`、`cities_GDP.xlsx`、`城市编号映射.csv` 和 `od_path_link_dic.txt` 的目录。程序直接读取服务器原始格式。安装依赖后，第一条建模命令用于核验，下一条命令进行 60 秒试跑。

```bash
python -m pip install -r requirements.txt
python -m airrail --data "DATA_DIR" --method m --check --verify-lp
python -m airrail --data "DATA_DIR" --method m --threads 2 --seconds 60 --output runs/m.json --solution runs/m.sol
```

| 参数 | 模型文件 | 默认时间限制 | 指纹 |
| --- | --- | --- | --- |
| `--method m` | [`model_m.py`](../airrail/model_m.py) | 18,000 秒 | `94ea0738` |
| `--method mc` | [`model_mc.py`](../airrail/model_mc.py) | 未设置 | `14a5210a` |
| `--method mr` | [`model_mr.py`](../airrail/model_mr.py) | 18,000 秒 | `dcfa9197` |

完整算例未指定 `--threads` 时沿用原脚本的 64 线程。各脚本的需求取整顺序、效用参数、离散点设置均按各自版本保留。若要沿用原始求解设置，去掉 `--threads 2 --seconds 60`。

**查看求解结果**　`source` 对应上表中的模型文件。`built` 表示只完成了建模检查。`optimal` 表示求解器在容差内判定最优。`time_limit` 表示达到时限，此时请同时查看 `incumbent`（当前可行解目标值）、`upper_bound`（上界）及 `relative_gap`（相对间隙）。有可行解时，`.sol` 文件保存各个变量的值。

**核验范围**　三份模型的规模、指纹和 LP 导出文件均与模型文件一致。GitHub 自动测试使用虚拟数据。组内在本机设置 `AIRRAIL_DATA` 和 `AIRRAIL_SOURCE` 两个环境变量后，可以分别检查完整模型和原始脚本版本。详见[核验记录](validation.md)。
