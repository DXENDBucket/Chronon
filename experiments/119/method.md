# 119 · 只测建场前的原始世界

诊断样本。沿用 [92](../92/method.md) 的固定快照、NeoForge、Stone Line、启动参数与原始路径探针，只放宽建场断言以允许零生产线。保留全部 16 个常驻区块、世界更新、20 TPS 调度和完整 tickServer。三次新进程各运行 521 刻，正式 121 至 480 刻。没有玩家、机器、漏斗和交付。关闭同步资源采样。记录超过 100 μs 和 1 ms 的次数。

Sol 提议用实际空场测量，检查第 93 轮中固定其余段的假设。这个实验不计入任何生产成绩，只用于研究世界本身和观测成本。空世界改变了区块、CPU 频率、缓存、分配和存盘条件，不能用来给生产线减掉一个常数。

[采集](../../tools/noise119_runs.py) · [离线复算](../../tools/noise119_report.py) · [测试](../../tools/test_noise119_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-119` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/noise119_report.py experiments/119 --output .local/check119
python -S -X utf8 -m unittest discover -s tools -p "test_noise119*.py" -v
python -u -S -X utf8 tools/noise119_runs.py .local/new119/runs
python -S -X utf8 tools/noise119_report.py .local/new119 --output .local/new119/results
```
