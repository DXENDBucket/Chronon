# 117 · 同一进度的冷启动还能保证同序吗

另采集一个独立的进度 5 快照，从同一份 C 副本分别冷启动三次原循环和三次候选，按 PC、CP、PC 排列。在 controls.csv 中比较全部 15 个组合，包含同版本内部对照。两两比较并不独立。先看重启原路径能否复现自己的全局事件顺序。

```powershell
python -u -S -X utf8 tools/save117_runs.py .local/new117/runs
python -S -X utf8 tools/save117_report.py .local/new117 --output .local/new117/results
```

[结果](README.md) · [输入](../../tools/save117_runs.py) · [分析](../../tools/save117_report.py) · [测试](../../tools/test_save117_report.py)

沿用[116](../116/method.md)真实四个进程，先比较 1,024 站刚从同一快照加载的六项状态，再比较第一刻到结束为止的实际列表、事件先后、回调时输入数量和刻末状态。

将进度 5 的保存帧编号为 13。冷启动第一次 tickServer 入口先读快照，此后编号为 14 至 40。用 116 的单次三方对照比较不中断的直接执行与冷启原循环、不中断的直接执行与冷启候选、两次冷启之间的差别。记录首次差异的站点，不重排事件。出现顺序差异不等于物品丢失。核验每站实际输入、输出总量和冷却，统计机器先于漏斗的站点、实际授权和分派次数。再用本轮的六次冷启判断原循环自身的稳定性。

在标签 `experiment-117` 根目录离线复算。原始数据包含 116 的四次运行和本轮的[八次运行](runs/manifest.json)，两批分别核对各自的副本与环境。

```powershell
python -S -X utf8 tools/save117_report.py experiments/117 --output .local/check117
python -S -X utf8 -m unittest discover -s tools -p "test_save117*.py" -v
```
