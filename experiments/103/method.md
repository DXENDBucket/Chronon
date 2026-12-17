# 103 · 单个共同相位，逐刻写回全组状态

沿用[第 100 轮](../100/method.md)同一封闭 1,024 对站点的服内行为试验。P 完整原包装和实际库存方法，C 在已核对列表的 [直接循环](../95/Term95.java) 和 [融合转运](../100/Delta100.java) 上加 [共享相位](Phase103.java)。同一个 jar 就地切换。第 8 刻后每个压机都安装了新分裂的原料，工作为零，漏斗冷却为 8。用一个 1 至 7 的相位记录下次纯推进。每刻当场写回所有真实进度、冷却和上次更新时间，并在无回调区间内对 16 个实际区块分别标脏。到下一次传输仍按原顺序检查和执行每个事件。未用测试的步号驱动执行。没有把结算留到下一刻。

[撤销钩子](Expose103.java) 拦截压机返回可变输入、直接写入与重载，拦截漏斗改冷却和重载。布局变化沿用 67 的撤销。任意一台失败都会退出整组。只豁免已核实无回调的新栈安装和测试夹具只读审计。没有外部访问字段、额外容器钩子、卸载、异步读写或待执行的其他 ticker。以存档的原字段为准，丢弃相位后可用原方法继续。

第 16 刻较晚的 Before 取出前一台刚装入的真实栈，在原对象上 split，取走的单件放回该台来源槽 1。第 32 刻再做取消、跨机取料和改块，35 刻复位。逐项比较全场状态摘要、逐台库存守恒、时间戳、事件和前八台完整数据，另查哪些刻确实走了共同推进。与 [102](../102/method.md) 的单步模型分开。

[采集](../../tools/orbit103_runs.py) · [离线复算](../../tools/orbit103_report.py) · [测试](../../tools/test_orbit103_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-103` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/orbit103_report.py experiments/103 --output .local/check103
python -S -X utf8 -m unittest discover -s tools -p "test_orbit103*.py" -v
python -u -S -X utf8 tools/orbit103_runs.py .local/new103/runs
python -S -X utf8 tools/orbit103_report.py .local/new103 --output .local/new103/results
```
