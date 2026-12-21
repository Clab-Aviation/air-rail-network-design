# 空铁联运航线网络设计

[项目主页](../README.md) · [模型说明](model.md) · [21 城市算例](validation.md)

我们从航空公司的视角研究民航与铁路在航线网络中的竞争与合作。模型以每周利润最大化为目标，联合优化航段选择、各机型的航班频率和中转机场的服务水平。仓库提供论文的 Python 实现，使用 **Gurobi** 求解。

## 非凸主模型 M 及其两种近似形式

**M**（[`model_m.py`](../airrail/model_m.py)）是原始非凸航线网络设计模型，使用指数函数和二次约束刻画旅客选择行为。

**MC** 和 **MR** 分别是 M 的保守近似和松弛近似。令 α 表示行程的市场份额，重构后的旅客选择约束左侧为 ln(α) − ln(1 − α)。两种近似都对第一项进行分段线性近似，对第二项使用一组线性不等式。

| 近似形式 | 代码 | ln(α) | ln(1 − α) |
| --- | --- | --- | --- |
| **MC** 保守近似 | [`model_mc.py`](../airrail/model_mc.py) | 用相邻切线的交点构造分段线性上界 | 用割线构造下界 |
| **MR** 松弛近似 | [`model_mr.py`](../airrail/model_mr.py) | 用割线插值构造分段线性下界 | 用切线外逼近构造上界 |

由于第二项带负号，MC 抬高约束左侧的值，收紧旅客选择约束。MR 降低左侧的值，放松旅客选择约束。

## 共用代码

| 文件 | 用途 |
| --- | --- |
| [`model.py`](../airrail/model.py) | 主模型及两种近似共用的变量、网络约束和利润函数。`populate` 负责组装模型，`set_profit` 定义利润 |
| [inputs.py](../airrail/inputs.py) | 读取原始文件，计算需求、票价、效用、成本，筛选中转行程 |
| [solve.py](../airrail/solve.py) | 调用 Gurobi，输出求解状态、目标值、上界和相对间隙 |
| [demo.py](../airrail/demo.py) | 两个城市之间的双向直飞示例 |

## 运行环境

当前代码统一使用 **Python 3.12** 和 **Gurobi 13.0.4**。在 Python 3.12 环境中进入仓库根目录，安装一次[依赖库](../requirements.txt)即可运行两城市示例和 21 城市算例。

```bash
python -m pip install -r requirements.txt
```

两城市示例可使用有效的 Gurobi 小规模许可。求解 21 城市算例需要支持完整问题规模的有效许可。

## 两城市示例

我们提供了一个两城市虚拟算例，无需研究数据即可运行。主模型在该示例中的每周利润约为 **5,036.61**。

```bash
python -m airrail --demo --method m --output runs/demo.json
```

## 运行 21 城市算例

论文研究的网络包含 21 个城市、72 条有向航段和 182 个有向起讫点市场。主模型和两种近似的变量及约束数量见[算例规模表](validation.md#formulation-sizes)。

**数据可用性**　研究数据未随仓库分发。已获得数据的读者可将 `DATA_DIR` 替换为存放[五个输入文件](model.md#input-files)的目录。

根据需要选择主模型 M、保守近似 MC 或松弛近似 MR 的求解命令。

```bash
python -m airrail --data "DATA_DIR" --method m  --output runs/m.json
python -m airrail --data "DATA_DIR" --method mc --output runs/mc.json
python -m airrail --data "DATA_DIR" --method mr --output runs/mr.json
```

## 查看求解结果

程序将求解摘要保存在 `runs/` 目录下的 JSON 文件中。若要查看主模型的航班频率和中转服务决策，可在 M 的命令末尾加上 `--solution runs/m.sol`。求解器找到可行解后会将变量值写入该文件。

先查看 `status`。`optimal` 表示求解器在容差内判定最优。`time_limit` 表示达到时限，此时需结合 `incumbent`（当前最佳可行解目标值）、`upper_bound`（目标值上界）和 `relative_gap`（相对最优性间隙）判断解的质量。
