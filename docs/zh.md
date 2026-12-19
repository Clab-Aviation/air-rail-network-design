# 空铁联运航线网络设计

从仓库根目录运行以下命令。建议使用 Python 3.12 或 3.13。默认的 HiGHS 随 SciPy 安装，无需商业许可证。

```bash
python -m pip install -r requirements.txt
python -m airrail examples/demo.json --output runs/demo.json
python -m unittest discover -s tests -v
```

合成算例包含四条有向航段、两种机型和八个市场。预期周利润为 **189,639.25**，机场 B 开通第二级中转服务。完整结果保存在 `runs/demo.json`，包括分机型班次、各行程客流、收入和成本。

## 如何选择求解方法

- `--method m` 在整数班次上计算精确 MNL 份额上限。使用 `--backend native` 可调用 Gurobi 的指数和二次约束。
- `--method mc` 给出保守近似。其可行解满足原始 MNL 上限。
- `--method mr` 给出松弛近似。其最优值可用于估计上界，客流可能超过真实 MNL 份额。
- `--spacing uniform` 和 `--spacing slope` 对应论文图 6 的两种划分。可以用 `--intervals` 指定区间数。

```bash
python -m airrail.compare examples/demo.json --scales 1 1.5 2 2.5 3 --intervals 10 20 100
```

批量结果保存在 `runs/comparison.csv`。先看求解状态和相对间隙。出现 `limit` 表示达到求解限制，有可行解时可查看其利润，不能直接认定达到最优。没有可行解时程序返回退出码 2。

## 使用课题组数据

[数据转换与复核记录](validation.md)列出所需的五个文件和复现命令。原始表格、论文全文、求解器许可证和生成的实验数据均不随仓库分发。当前实现假定每个市场只有一个由本公司决定班次的行程，其余选项效用固定。

默认规则按论文公式（6）处理包含两个候选航段的行程，并将所有候选空空中转行程计入中转服务。用 `--legacy` 可对照原脚本的航段联动和中转统计口径。两种口径结果有明显差异，引用时请同时注明参数和口径。旧口径在需求倍数 3 时与论文表 1 相差约 0.026%，原因尚未完全核实。
